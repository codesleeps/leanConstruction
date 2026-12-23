"""Fuel reconciliation API: bowser deliveries vs plant hours.

Mounted at /api/v1 (see app.main):
  POST /api/v1/fuel/deliveries      multipart CSV upload of fuel deliveries
  POST /api/v1/fuel/usage           multipart CSV upload of plant hours + burn rate
  GET  /api/v1/fuel/reconciliation  per-bowser delivered vs accounted litres

Uploads are parsed in memory — nothing is written to disk and file contents are
never logged.
"""
import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import User
from ..services.fuel_reconciliation import (
    ALLOWED_EXTENSIONS,
    DEFAULT_THRESHOLD_PCT,
    MAX_FILE_BYTES,
    FuelImportError,
    import_deliveries,
    import_usage,
    reconcile,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Fuel"])


async def _read_upload(file: UploadFile) -> bytes:
    suffix = ""
    if file.filename and "." in file.filename:
        suffix = "." + file.filename.rsplit(".", 1)[1].lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix or '(none)'}' — upload a .csv file.",
        )
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413, detail="File is too large — maximum size is 5 MB"
        )
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    return data


@router.post("/fuel/deliveries")
async def upload_deliveries(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    mode: str = Form(default="replace"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    data = await _read_upload(file)
    try:
        return import_deliveries(
            db, user=current_user, project_id=project_id, data=data, mode=mode
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/fuel/usage")
async def upload_usage(
    file: UploadFile = File(...),
    project_id: int = Form(...),
    mode: str = Form(default="replace"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    data = await _read_upload(file)
    try:
        return import_usage(
            db, user=current_user, project_id=project_id, data=data, mode=mode
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("/fuel/reconciliation")
def get_reconciliation(
    project_id: int = Query(...),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    threshold_pct: float = Query(default=DEFAULT_THRESHOLD_PCT, ge=0, le=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    try:
        return reconcile(
            db,
            user=current_user,
            project_id=project_id,
            from_date=from_date,
            to_date=to_date,
            threshold_pct=threshold_pct,
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

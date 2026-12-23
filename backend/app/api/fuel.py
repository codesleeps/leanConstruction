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
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import User
from ..services.fuel_reconciliation import (
    ALLOWED_EXTENSIONS,
    DEFAULT_THRESHOLD_PCT,
    DIESEL_CO2E_KG_PER_LITRE,
    MAX_FILE_BYTES,
    FuelImportError,
    add_delivery,
    add_usage,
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
    price_per_litre: Optional[float] = Query(default=None, ge=0),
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
            price_per_litre=price_per_litre,
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


class FuelDeliveryEntry(BaseModel):
    project_id: int
    delivered_on: date
    bowser: str = Field(min_length=1, max_length=120)
    litres: float = Field(gt=0, le=100000)
    invoice_no: Optional[str] = Field(default=None, max_length=120)
    supplier: Optional[str] = Field(default=None, max_length=120)


class FuelUsageEntry(BaseModel):
    project_id: int
    used_on: date
    bowser: str = Field(min_length=1, max_length=120)
    plant: str = Field(min_length=1, max_length=120)
    hours: float = Field(gt=0, le=24)
    burn_rate_lph: float = Field(gt=0, le=500)


@router.post("/fuel/deliveries/entry")
def create_delivery_entry(
    payload: FuelDeliveryEntry,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Quick-add one bowser delivery without a CSV (mobile-friendly)."""
    try:
        return add_delivery(
            db,
            user=current_user,
            project_id=payload.project_id,
            delivered_on=payload.delivered_on,
            bowser=payload.bowser,
            litres=payload.litres,
            invoice_no=payload.invoice_no,
            supplier=payload.supplier,
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.post("/fuel/usage/entry")
def create_usage_entry(
    payload: FuelUsageEntry,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Quick-add one plant usage row without a CSV (mobile-friendly)."""
    try:
        return add_usage(
            db,
            user=current_user,
            project_id=payload.project_id,
            used_on=payload.used_on,
            bowser=payload.bowser,
            plant=payload.plant,
            hours=payload.hours,
            burn_rate_lph=payload.burn_rate_lph,
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

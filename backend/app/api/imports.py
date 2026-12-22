"""Programme import + project listing API.

Mounted at /api/v1 (see app.main):
  POST /api/v1/import/programme          multipart upload of a CSV/XLSX programme
  GET  /api/v1/projects                  current user's projects + task counts
  GET  /api/v1/projects/{id}/tasks       tasks ordered by start date (nulls last)

Uploads are parsed in memory — nothing is written to disk and file contents are
never logged.
"""
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import Project, Task, User
from ..services.programme_import import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_BYTES,
    ProgrammeImportError,
    import_programme,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Import"])


def _iso_date(value):
    if value is None:
        return None
    return value.date().isoformat() if hasattr(value, "date") and callable(value.date) else str(value)


def _serialise_task(task: Task):
    return {
        "id": task.id,
        "project_id": task.project_id,
        "name": task.name,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "estimated_hours": task.estimated_hours,
        "actual_hours": task.actual_hours,
        "progress": task.progress,
        "start_date": task.start_date.isoformat() if task.start_date else None,
        "end_date": task.end_date.isoformat() if task.end_date else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }


@router.post("/import/programme")
async def upload_programme(
    file: UploadFile = File(...),
    project_name: Optional[str] = Form(default=None),
    mode: str = Form(default="replace"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Import a construction programme (CSV or Excel) as Project + Task rows."""
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{extension or 'unknown'}'. "
                "Upload a .csv, .xlsx or .xlsm programme file."
            ),
        )

    # Read at most slightly over the limit so we can reject oversized files
    # without pulling arbitrary data into memory. Nothing is written to disk.
    data = await file.read(MAX_FILE_BYTES + 1)
    await file.close()

    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File is too large — maximum size is 5 MB")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    try:
        result = import_programme(
            db,
            user=current_user,
            data=data,
            filename=filename,
            project_name=project_name,
            mode=mode,
        )
    except ProgrammeImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    logger.info(
        "Programme import: project_id=%s rows_read=%s created=%s deleted=%s mode=%s",
        result["project_id"],
        result["rows_read"],
        result["tasks_created"],
        result["tasks_deleted"],
        result["mode"],
    )
    return result


@router.get("/projects")
def list_projects(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List the current user's projects with task counts and date span."""
    rows = (
        db.query(
            Project,
            func.count(Task.id),
            func.min(Task.start_date),
            func.max(Task.end_date),
        )
        .outerjoin(Task, Task.project_id == Project.id)
        .filter(Project.owner_id == current_user.id)
        .group_by(Project.id)
        .order_by(Project.created_at.desc(), Project.id.desc())
        .all()
    )

    projects = []
    for project, task_count, min_start, max_end in rows:
        start_value = min_start if min_start is not None else (
            project.start_date.date() if project.start_date else None
        )
        end_value = max_end if max_end is not None else (
            project.end_date.date() if project.end_date else None
        )
        projects.append(
            {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "status": project.status,
                "task_count": task_count or 0,
                "start_date": start_value.isoformat() if hasattr(start_value, "isoformat") else start_value,
                "end_date": end_value.isoformat() if hasattr(end_value, "isoformat") else end_value,
                "created_at": project.created_at.isoformat() if project.created_at else None,
            }
        )
    return {"projects": projects}


@router.get("/projects/{project_id}/tasks")
def list_project_tasks(
    project_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List tasks for a project the current user owns (404 otherwise)."""
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    tasks = (
        db.query(Task)
        .filter(Task.project_id == project.id)
        # Nulls last across SQLite and Postgres: boolean False (has date) sorts first.
        .order_by(Task.start_date.is_(None), Task.start_date.asc(), Task.id.asc())
        .all()
    )
    return {
        "project_id": project.id,
        "project_name": project.name,
        "tasks": [_serialise_task(t) for t in tasks],
    }

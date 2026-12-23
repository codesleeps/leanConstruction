"""Quick waste-log capture (mobile-friendly single entry).

Mounted at /api/v1 (see app.main):
  POST /api/v1/projects/{project_id}/waste-logs

Waste log rows are what the site team recorded themselves — user-entered cost
and time impact, not modelled figures.
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import Project, User, WasteLog

router = APIRouter(tags=["Waste"])

# The eight lean wastes (DOWNTIME).
LEAN_WASTE_TYPES = {
    "defects": "Defects",
    "overproduction": "Overproduction",
    "waiting": "Waiting",
    "unused_talent": "Unused talent",
    "transportation": "Transportation",
    "inventory": "Inventory",
    "motion": "Motion",
    "overprocessing": "Over-processing",
}


class WasteEntry(BaseModel):
    waste_type: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=1, max_length=500)
    impact_cost: float = Field(ge=0, le=1e9)
    impact_time: float = Field(default=0, ge=0, le=10000)  # hours
    detected_at: Optional[datetime] = None


@router.post("/projects/{project_id}/waste-logs")
def create_waste_log(
    project_id: int,
    payload: WasteEntry,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Record one waste observation against a project (quick-add form)."""
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    waste_type = payload.waste_type.strip().lower()
    if waste_type not in LEAN_WASTE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"waste_type must be one of {sorted(LEAN_WASTE_TYPES)}",
        )

    row = WasteLog(
        project_id=project.id,
        waste_type=waste_type,
        description=payload.description.strip(),
        impact_cost=round(payload.impact_cost, 2),
        impact_time=round(payload.impact_time or 0, 2),
        detected_at=payload.detected_at or datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "project_id": project.id,
        "project_name": project.name,
        "waste_type": row.waste_type,
        "description": row.description,
        "impact_cost": row.impact_cost,
        "impact_time": row.impact_time,
        "detected_at": row.detected_at.isoformat() if row.detected_at else None,
    }

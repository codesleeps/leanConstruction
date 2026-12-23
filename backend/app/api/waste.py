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
    from ..integrations.webhooks import dispatch as _dispatch_webhooks

    _dispatch_webhooks(
        db,
        current_user.id,
        "waste.logged",
        {
            "waste_log_id": row.id,
            "project_id": project.id,
            "project_name": project.name,
            "waste_type": row.waste_type,
            "description": row.description,
            "impact_cost": row.impact_cost,
            "impact_time": row.impact_time,
            "detected_at": row.detected_at.isoformat() if row.detected_at else None,
        },
    )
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


@router.get("/projects/{project_id}/waste-logs")
def list_waste_logs(
    project_id: int,
    limit: int = 100,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Most recent waste observations for a project."""
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    rows = (
        db.query(WasteLog)
        .filter(WasteLog.project_id == project.id)
        .order_by(WasteLog.detected_at.desc())
        .limit(max(1, min(limit, 500)))
        .all()
    )
    return {
        "project_id": project.id,
        "count": len(rows),
        "logs": [
            {
                "id": r.id,
                "waste_type": r.waste_type,
                "waste_label": LEAN_WASTE_TYPES.get(r.waste_type, r.waste_type),
                "description": r.description,
                "impact_cost": r.impact_cost,
                "impact_time": r.impact_time,
                "detected_at": r.detected_at.isoformat() if r.detected_at else None,
            }
            for r in rows
        ],
    }


@router.get("/projects/{project_id}/waste-insights")
def waste_insights(
    project_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Flag unusual waste entries and the dominant waste category.

    Detection is a transparent statistical screen over the project's own
    logged entries: an entry is flagged when its cost is more than twice the
    project's mean entry cost and more than one standard deviation above it.
    No model, no external data — every figure comes from the waste logs.
    """
    import statistics

    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == current_user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    rows = (
        db.query(WasteLog)
        .filter(WasteLog.project_id == project.id)
        .order_by(WasteLog.detected_at.desc())
        .all()
    )
    if not rows:
        return {
            "project_id": project.id,
            "entries": 0,
            "total_cost": 0.0,
            "total_time": 0.0,
            "by_category": [],
            "flags": [],
            "note": "No waste logs recorded yet — insights appear once entries exist.",
        }

    costs = [float(r.impact_cost or 0) for r in rows]
    mean = statistics.fmean(costs)
    stdev = statistics.pstdev(costs) if len(costs) > 1 else 0.0
    threshold = max(mean * 2, mean + stdev) if stdev else mean * 2

    by_cat: dict[str, dict] = {}
    for r in rows:
        c = by_cat.setdefault(
            r.waste_type,
            {
                "waste_type": r.waste_type,
                "waste_label": LEAN_WASTE_TYPES.get(r.waste_type, r.waste_type),
                "entries": 0,
                "cost": 0.0,
                "time": 0.0,
            },
        )
        c["entries"] += 1
        c["cost"] = round(c["cost"] + float(r.impact_cost or 0), 2)
        c["time"] = round(c["time"] + float(r.impact_time or 0), 2)

    total_cost = round(sum(costs), 2)
    by_category = sorted(by_cat.values(), key=lambda x: x["cost"], reverse=True)
    for c in by_category:
        c["share_pct"] = round((c["cost"] / total_cost) * 100, 1) if total_cost else 0.0

    flags = [
        {
            "id": r.id,
            "waste_type": r.waste_type,
            "waste_label": LEAN_WASTE_TYPES.get(r.waste_type, r.waste_type),
            "description": r.description,
            "impact_cost": r.impact_cost,
            "detected_at": r.detected_at.isoformat() if r.detected_at else None,
        }
        for r in sorted(rows, key=lambda r: float(r.impact_cost or 0), reverse=True)
        if costs and float(r.impact_cost or 0) > threshold and float(r.impact_cost or 0) > mean
    ]

    return {
        "project_id": project.id,
        "entries": len(rows),
        "total_cost": total_cost,
        "total_time": round(sum(float(r.impact_time or 0) for r in rows), 2),
        "mean_entry_cost": round(mean, 2),
        "flag_threshold": round(threshold, 2),
        "by_category": by_category,
        "flags": flags,
        "method": "Entry flagged when cost exceeds both 2x the project mean entry cost and mean + 1 sd.",
    }

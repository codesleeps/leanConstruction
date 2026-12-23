"""Last Planner metrics: weekly PPC and reasons for non-completion.

Mounted at /api/v1 (see app.main):
  GET   /api/v1/last-planner/ppc?project_id=&weeks=8
  PATCH /api/v1/tasks/{task_id}       set status and/or blocker_reason

PPC (Percent Plan Complete) is the share of tasks planned to finish in a week
(task.end_date falls in that Mon-Sun week) that were completed. Reasons for
non-completion are recorded on the task as `blocker_reason`.
"""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import Project, Task, User

router = APIRouter(tags=["Last Planner"])

# Standard lean construction reasons for non-completion.
REASONS = [
    "Prerequisite work not complete",
    "Design / information late",
    "Materials not delivered",
    "Labour shortfall",
    "Plant / equipment unavailable",
    "Access / space not available",
    "Weather",
    "Client change",
    "Rework / defects",
    "Permits / approvals",
    "Other",
]
VALID_STATUSES = {"pending", "in_progress", "completed"}


def _week_bounds(day: date):
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def _owned_project(db: Session, user: User, project_id: int) -> Project:
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _task_summary(t: Task) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "status": t.status,
        "priority": t.priority,
        "blocker_reason": t.blocker_reason,
        "end_date": t.end_date.isoformat() if t.end_date else None,
        "progress": t.progress,
    }


def _week_stats(tasks, week_start: date) -> dict:
    planned = len(tasks)
    completed = sum(1 for t in tasks if (t.status or "") == "completed")
    ppc = round(completed / planned * 100.0, 1) if planned else None
    counts: dict[str, int] = {}
    for t in tasks:
        if (t.status or "") != "completed":
            key = (t.blocker_reason or "").strip() or "Not recorded"
            counts[key] = counts.get(key, 0) + 1
    reasons = [
        {"reason": r, "count": c}
        for r, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    ws, we = _week_bounds(week_start)
    return {
        "week_start": ws.isoformat(),
        "week_end": we.isoformat(),
        "planned": planned,
        "completed": completed,
        "ppc": ppc,
        "reasons": reasons,
    }


@router.get("/last-planner/ppc")
def get_ppc(
    project_id: int = Query(...),
    weeks: int = Query(default=8, ge=1, le=52),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Weekly Percent Plan Complete for a project plus reasons for non-completion."""
    project = _owned_project(db, current_user, project_id)
    tasks = (
        db.query(Task)
        .filter(Task.project_id == project.id, Task.end_date.is_not(None))
        .all()
    )

    buckets: dict[date, list] = {}
    for t in tasks:
        ws, _ = _week_bounds(t.end_date)
        buckets.setdefault(ws, []).append(t)

    today = date.today()
    current_ws, _ = _week_bounds(today)
    buckets.setdefault(current_ws, [])

    keep = sorted(buckets.keys(), reverse=True)[:weeks]
    keep_set = set(keep)
    if current_ws not in keep_set:
        keep.append(current_ws)
    ordered = sorted(set(keep))

    series = [_week_stats(buckets[ws], ws) for ws in ordered]

    total_planned = sum(w["planned"] for w in series)
    total_completed = sum(w["completed"] for w in series)

    current_tasks = sorted(
        buckets.get(current_ws, []),
        key=lambda t: (t.end_date or date.max, t.id),
    )
    current = _week_stats(buckets.get(current_ws, []), current_ws)
    current["tasks"] = [_task_summary(t) for t in current_tasks]

    return {
        "project_id": project.id,
        "project_name": project.name,
        "overall_ppc": (
            round(total_completed / total_planned * 100.0, 1)
            if total_planned
            else None
        ),
        "weeks": series,
        "current_week": current,
        "reasons_options": REASONS,
        "tasks_without_dates": db.query(Task)
        .filter(Task.project_id == project.id, Task.end_date.is_(None))
        .count(),
    }


class TaskUpdate(BaseModel):
    status: Optional[str] = None
    blocker_reason: Optional[str] = Field(default=None, max_length=120)


@router.patch("/tasks/{task_id}")
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Update a task's status and/or record why it was not completed."""
    task = (
        db.query(Task)
        .join(Project, Project.id == Task.project_id)
        .filter(Task.id == task_id, Project.owner_id == current_user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if payload.status is not None:
        if payload.status not in VALID_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"status must be one of {sorted(VALID_STATUSES)}",
            )
        task.status = payload.status
        if payload.status == "completed":
            task.blocker_reason = None

    if payload.blocker_reason is not None:
        reason = payload.blocker_reason.strip()
        if len(reason) > 120:
            raise HTTPException(status_code=400, detail="blocker_reason is too long")
        task.blocker_reason = reason or None

    if payload.status is None and payload.blocker_reason is None:
        raise HTTPException(status_code=400, detail="Nothing to update")

    db.commit()
    db.refresh(task)
    return _task_summary(task)

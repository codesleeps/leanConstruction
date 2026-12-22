"""Lightweight site analytics: cookie-free page view counting."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import PageView

router = APIRouter(prefix="/analytics", tags=["analytics"])


class PageViewIn(BaseModel):
    path: str = Field(min_length=1, max_length=255)
    referrer: Optional[str] = Field(default=None, max_length=255)


@router.post("/pageview")
def track_pageview(body: PageViewIn, request: Request, db: Session = Depends(get_db)):
    path = body.path.split("?", 1)[0][:255]
    if not path.startswith("/"):
        path = "/" + path
    row = PageView(
        path=path,
        referrer=(body.referrer or "")[:255] or None,
        user_agent=(request.headers.get("user-agent") or "")[:255] or None,
    )
    db.add(row)
    db.commit()
    return {"status": "success"}


@router.get("/pageviews/summary")
def pageview_summary(days: int = 7, db: Session = Depends(get_db)):
    days = max(1, min(days, 90))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        db.query(PageView.path, func.count(PageView.id).label("views"))
        .filter(PageView.created_at >= since)
        .group_by(PageView.path)
        .order_by(func.count(PageView.id).desc())
        .limit(30)
        .all()
    )
    total = sum(r.views for r in rows)
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today = db.query(func.count(PageView.id)).filter(PageView.created_at >= today_start).scalar() or 0
    return {
        "window_days": days,
        "total_views": total,
        "today_views": today,
        "top_pages": [{"path": r.path, "views": r.views} for r in rows],
    }

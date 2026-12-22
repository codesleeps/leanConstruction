"""Product feedback collection endpoints."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import SECRET_KEY, ALGORITHM
from ..database import SessionLocal, get_db
from ..models import UserFeedback, User
from jose import JWTError, jwt

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    rating: Optional[int] = Field(default=None, ge=-1, le=1)
    comment: Optional[str] = Field(default=None, max_length=2000)
    page: Optional[str] = Field(default=None, max_length=255)


def _optional_user(authorization: Optional[str], db: Session):
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    try:
        payload = jwt.decode(authorization.split(" ", 1)[1].strip(), SECRET_KEY, algorithms=[ALGORITHM])
        uid = payload.get("sub")
        return db.query(User).filter(User.id == int(uid)).first() if uid is not None else None
    except (JWTError, ValueError, TypeError):
        return None


@router.post("")
def submit_feedback(
    body: FeedbackIn,
    request: Request,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
):
    """Store a thumbs up/down and/or free-text comment. Auth is optional."""
    user = _optional_user(authorization, db)
    row = UserFeedback(
        rating=body.rating,
        comment=(body.comment or "").strip() or None,
        page=body.page,
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        user_agent=(request.headers.get("user-agent") or "")[:255],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"status": "success", "id": row.id, "created_at": row.created_at.isoformat()}


@router.get("/summary")
def feedback_summary(db: Session = Depends(get_db)):
    total = db.query(func.count(UserFeedback.id)).scalar() or 0
    up = db.query(func.count(UserFeedback.id)).filter(UserFeedback.rating == 1).scalar() or 0
    down = db.query(func.count(UserFeedback.id)).filter(UserFeedback.rating == -1).scalar() or 0
    recent = (
        db.query(UserFeedback)
        .order_by(UserFeedback.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "total": total,
        "thumbs_up": up,
        "thumbs_down": down,
        "recent": [
            {
                "id": r.id,
                "rating": r.rating,
                "comment": r.comment,
                "page": r.page,
                "user_email": r.user_email,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in recent
        ],
    }

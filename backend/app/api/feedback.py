"""Product feedback collection endpoints."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import SECRET_KEY, ALGORITHM
from ..database import SessionLocal, get_db
from ..models import SupportTicket, UserFeedback, User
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
        sub = payload.get("sub")
        if sub is None:
            return None
        # Access tokens carry the email in `sub`; accept a numeric id too.
        try:
            return db.query(User).filter(User.id == int(sub)).first()
        except (ValueError, TypeError):
            return db.query(User).filter(User.email == str(sub)).first()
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


class SupportIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=5, max_length=4000)
    priority: Optional[str] = Field(default="normal", pattern="^(normal|high)$")


@router.post("/support")
def create_support_ticket(
    body: SupportIn,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
):
    """Raise a support ticket. Notifies the team inbox by email."""
    from ..integrations.email_service import EmailService

    user = _optional_user(authorization, db)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in to raise a support ticket")

    ticket = SupportTicket(
        user_id=user.id,
        user_email=user.email,
        subject=body.subject.strip(),
        message=body.message.strip(),
        priority=body.priority or "normal",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    notified = False
    try:
        import os

        inbox = os.getenv("SUPPORT_INBOX") or os.getenv("FROM_EMAIL") or "info@leanaiconstruction.com"
        label = "PRIORITY" if ticket.priority == "high" else "Support"
        email = EmailService()
        result = email.send_email(
            to_email=inbox,
            subject=f"[{label}] {ticket.subject} (ticket #{ticket.id})",
            html_content=(
                f"<p><b>From:</b> {user.full_name or user.email} &lt;{user.email}&gt;"
                f"<br><b>Company:</b> {user.company or '-'}"
                f"<br><b>Priority:</b> {ticket.priority}"
                f"<br><b>Ticket:</b> #{ticket.id}</p>"
                f"<p>{ticket.message}</p>"
            ),
        )
        notified = bool(result.get("success"))
    except Exception:
        notified = False

    return {
        "status": "success",
        "id": ticket.id,
        "priority": ticket.priority,
        "notified": notified,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
    }


@router.get("/support")
def list_support_tickets(
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
):
    """List the signed-in user's own support tickets."""
    user = _optional_user(authorization, db)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in to view support tickets")
    rows = (
        db.query(SupportTicket)
        .filter(SupportTicket.user_id == user.id)
        .order_by(SupportTicket.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "tickets": [
            {
                "id": r.id,
                "subject": r.subject,
                "message": r.message,
                "priority": r.priority,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }

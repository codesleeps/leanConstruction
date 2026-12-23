"""Outbound webhook dispatch for user-defined custom integrations."""
import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests
from sqlalchemy.orm import Session

from ..models import OutboundWebhook

logger = logging.getLogger(__name__)
TIMEOUT_SECONDS = 5


def _subscribed(events: str, event: str) -> bool:
    tokens = {e.strip().lower() for e in (events or "").split(",") if e.strip()}
    return "*" in tokens or event.lower() in tokens


def _post_one(hook: OutboundWebhook, event: str, payload: Dict[str, Any], db: Session) -> int:
    body = json.dumps({"event": event, "sent_at": datetime.now(timezone.utc).isoformat(), "data": payload}, default=str)
    headers = {"Content-Type": "application/json", "X-Lean-Event": event}
    if hook.secret:
        sig = hmac.new(hook.secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        headers["X-Lean-Signature"] = f"sha256={sig}"
    status = 0
    try:
        resp = requests.post(hook.url, data=body, headers=headers, timeout=TIMEOUT_SECONDS)
        status = resp.status_code
    except Exception as exc:  # network failure — record, don't raise
        logger.warning("Webhook %s failed: %s", hook.id, exc)
    hook.last_status = status or None
    hook.last_sent_at = datetime.now(timezone.utc)
    db.add(hook)
    return status


def dispatch(db: Session, user_id: int, event: str, payload: Dict[str, Any]) -> List[int]:
    """POST event to every active webhook for this user subscribed to it."""
    hooks = (
        db.query(OutboundWebhook)
        .filter(OutboundWebhook.user_id == user_id, OutboundWebhook.active == True)  # noqa: E712
        .all()
    )
    results = []
    for hook in hooks:
        if _subscribed(hook.events, event):
            results.append(_post_one(hook, event, payload, db))
    db.commit()
    return results

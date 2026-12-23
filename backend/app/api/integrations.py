"""Integration connector API: catalog, OAuth connect flow, connections, sync.

Mounted at /api/v1/integrations (see app.main).

Flow:
  1. GET  /api/v1/integrations/catalog            -> what exists, what is configured
  2. GET  /api/v1/integrations/{provider}/authorize -> JSON {authorize_url, state}
  3. vendor redirects to GET /api/v1/integrations/{provider}/callback?code&state
  4. GET  /api/v1/integrations/connections          -> user's live connections
  5. GET  /api/v1/integrations/{provider}/projects  -> remote projects via stored token
"""
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from ..auth import ALGORITHM, SECRET_KEY, get_current_active_user
from ..database import get_db
from ..models import IntegrationConnection, User
from ..integrations import oauth, remote, tokens

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations", tags=["Integrations"])

STATE_TYPE = "integration_oauth"
STATE_TTL_MINUTES = 15
REFRESH_MARGIN_SECONDS = 120


# ----------------------------------------------------------------- helpers

def _make_state(user_id: int, provider_key: str, redirect_uri: str) -> str:
    payload = {
        "sub": str(user_id),
        "prov": provider_key,
        "red": redirect_uri,
        "typ": STATE_TYPE,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=STATE_TTL_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def _read_state(state: str, provider_key: str) -> Dict:
    try:
        payload = jwt.decode(state, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")
    if payload.get("typ") != STATE_TYPE:
        raise HTTPException(status_code=400, detail="Invalid OAuth state type")
    if (payload.get("prov") or "").lower() != provider_key.lower():
        raise HTTPException(status_code=400, detail="OAuth state provider mismatch")
    return payload


PUBLIC_BASE_FALLBACK = "https://leanaiconstruction.com/api/v1"


def _public_base(request: Optional[Request] = None) -> str:
    """Base URL under which the integrations router is mounted (/api/v1)."""
    env = os.getenv("INTEGRATIONS_PUBLIC_BASE_URL")
    if env:
        return env.rstrip("/")
    if request is not None:
        # Router is included with prefix "/api/v1" on the FastAPI app, which
        # sits behind a path-preserving proxy, so request.base_url omits it.
        return str(request.base_url).rstrip("/") + "/api/v1"
    return PUBLIC_BASE_FALLBACK


def _redirect_uri(request: Optional[Request], provider_key: str) -> str:
    return f"{_public_base(request)}/integrations/{provider_key}/callback"


def _provider_or_404(provider_key: str) -> oauth.Provider:
    provider = oauth.get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Unknown integration provider: {provider_key}")
    return provider


def _get_connection(db: Session, user_id: int, connectable_key: str) -> Optional[IntegrationConnection]:
    return (
        db.query(IntegrationConnection)
        .filter(
            IntegrationConnection.user_id == user_id,
            IntegrationConnection.provider == connectable_key,
        )
        .first()
    )


def _save_tokens(db: Session, conn: IntegrationConnection, payload: Dict) -> None:
    conn.access_token = tokens.encrypt(payload["access_token"])
    if payload.get("refresh_token"):
        conn.refresh_token = tokens.encrypt(payload["refresh_token"])
    expires_in = payload.get("expires_in")
    if expires_in:
        conn.expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
    if payload.get("scope"):
        conn.scopes = str(payload["scope"])[:500]
    conn.updated_at = datetime.now(timezone.utc)


def _fresh_access_token(db: Session, conn: IntegrationConnection, provider: oauth.Provider, force: bool = False) -> str:
    """Return a usable access token, refreshing it when near expiry."""
    expired = conn.expires_at is not None and (
        conn.expires_at.replace(tzinfo=conn.expires_at.tzinfo or timezone.utc)
        <= datetime.now(timezone.utc) + timedelta(seconds=REFRESH_MARGIN_SECONDS)
    )
    if force or expired:
        refresh = tokens.decrypt(conn.refresh_token)
        if refresh:
            try:
                payload = oauth.refresh_access_token(
                    provider, refresh, redirect_uri=_redirect_uri(None, provider.key)
                )
            except oauth.OAuthError as exc:
                raise HTTPException(status_code=exc.status_code if exc.status_code != 503 else 502, detail=str(exc))
            _save_tokens(db, conn, payload)
            db.commit()
            return tokens.decrypt(conn.access_token)
        if expired:
            raise HTTPException(status_code=401, detail="Access token expired and no refresh token is stored; reconnect the integration")
    access = tokens.decrypt(conn.access_token)
    if not access:
        raise HTTPException(status_code=401, detail="Stored token could not be decrypted; reconnect the integration")
    return access


def _sync_identity(db: Session, conn: IntegrationConnection, provider: oauth.Provider, access: str) -> None:
    """Best-effort: capture the vendor-side account id needed to scope API calls."""
    try:
        if provider.key == "procore" and not conn.external_id:
            company = remote.procore_company_id(access)
            if company:
                conn.external_id, conn.external_name = company["id"], company["name"]
        elif provider.key == "autodesk" and not conn.external_id:
            hub = remote.autodesk_first_hub(access)
            if hub:
                conn.external_id, conn.external_name = hub["id"], hub["name"]
    except remote.RemoteError as exc:
        logger.info("identity lookup skipped for %s: %s", provider.key, exc)
    db.commit()


def _connection_view(conn: IntegrationConnection) -> Dict:
    provider = oauth.get_provider(conn.provider)
    return {
        "provider": conn.provider,
        "name": provider.name if provider else conn.provider,
        "account": conn.external_name,
        "external_id": conn.external_id,
        "scopes": conn.scopes,
        "connected_at": conn.created_at.isoformat() if conn.created_at else None,
        "expires_at": conn.expires_at.isoformat() if conn.expires_at else None,
        "last_synced_at": conn.last_synced_at.isoformat() if conn.last_synced_at else None,
    }


# ----------------------------------------------------------------- catalog

@router.get("/catalog")
def integration_catalog():
    """List every advertised integration with its honest, live status."""
    items = []
    for provider in oauth.list_providers():
        target = oauth.resolve_connectable(provider)
        configured = oauth.is_configured(provider)
        if provider.auth == "oauth2":
            status = "available" if configured else "needs_credentials"
        elif provider.auth == "alias":
            status = "available" if configured else "needs_credentials"
        else:
            status = provider.auth  # partner | enterprise | unavailable
        items.append(
            {
                "key": provider.key,
                "name": provider.name,
                "logo": provider.logo,
                "auth": provider.auth,
                "status": status,
                "configured": configured,
                "connectable": target.key,
                "connectable_status": (
                    "available" if oauth.is_configured(target) else
                    (target.auth if target.auth != "oauth2" else "needs_credentials")
                ),
                "missing_env": oauth.missing_env(provider),
                "docs_url": provider.docs_url,
                "note": provider.note,
            }
        )
    return {"integrations": items, "connected_count": None}


# ------------------------------------------------------------- connect flow

@router.get("/{provider_key}/authorize")
def integration_authorize(
    provider_key: str,
    request: Request,
    redirect_uri: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_active_user),
):
    provider = _provider_or_404(provider_key)
    target = oauth.resolve_connectable(provider)
    uri = redirect_uri or _redirect_uri(request, provider_key)
    try:
        state = _make_state(current_user.id, provider_key, uri)
        authorize_url = oauth.build_authorize_url(target, state, uri)
    except oauth.OAuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"authorize_url": authorize_url, "state": state, "provider": provider_key, "connectable": target.key, "redirect_uri": uri}


@router.get("/{provider_key}/callback")
def integration_callback(
    provider_key: str,
    request: Request,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    error_description: Optional[str] = Query(default=None),
    realmId: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    if error:
        raise HTTPException(status_code=400, detail=f"Vendor denied authorisation: {error} {error_description or ''}".strip())
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing code or state in OAuth callback")

    provider = _provider_or_404(provider_key)
    target = oauth.resolve_connectable(provider)
    payload_state = _read_state(state, provider_key)
    user = db.query(User).filter(User.id == int(payload_state["sub"])).first()
    if not user:
        raise HTTPException(status_code=400, detail="OAuth state refers to an unknown user")

    redirect_uri = payload_state.get("red") or _redirect_uri(request, provider_key)
    try:
        token_payload = oauth.exchange_code(target, code, redirect_uri)
    except oauth.OAuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    conn = _get_connection(db, user.id, target.key)
    if not conn:
        conn = IntegrationConnection(user_id=user.id, provider=target.key, access_token="")
        db.add(conn)
    if realmId:
        conn.external_id, conn.external_name = realmId, f"QuickBooks company {realmId}"
    _save_tokens(db, conn, token_payload)
    db.commit()

    access = tokens.decrypt(conn.access_token)
    if access:
        _sync_identity(db, conn, target, access)

    return {
        "status": "connected",
        "provider": provider_key,
        "connectable": target.key,
        "account": conn.external_name,
        "connection": _connection_view(conn),
    }


# ------------------------------------------------------------ connections

@router.get("/connections")
def list_connections(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    conns = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.user_id == current_user.id)
        .order_by(IntegrationConnection.provider)
        .all()
    )
    return {"connections": [_connection_view(c) for c in conns]}


@router.delete("/connections/{provider_key}")
def delete_connection(
    provider_key: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    provider = _provider_or_404(provider_key)
    target = oauth.resolve_connectable(provider)
    conn = _get_connection(db, current_user.id, target.key)
    if not conn:
        raise HTTPException(status_code=404, detail="No connection stored for this provider")
    db.delete(conn)
    db.commit()
    return {"status": "disconnected", "provider": target.key}


@router.post("/{provider_key}/refresh")
def refresh_connection(
    provider_key: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    provider = _provider_or_404(provider_key)
    target = oauth.resolve_connectable(provider)
    conn = _get_connection(db, current_user.id, target.key)
    if not conn:
        raise HTTPException(status_code=404, detail="No connection stored for this provider")
    _fresh_access_token(db, conn, target, force=True)
    return _connection_view(conn)


@router.get("/{provider_key}/projects")
def list_remote_projects(
    provider_key: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Fetch remote projects from the vendor using the stored connection."""
    provider = _provider_or_404(provider_key)
    target = oauth.resolve_connectable(provider)
    conn = _get_connection(db, current_user.id, target.key)
    if not conn:
        raise HTTPException(status_code=404, detail=f"{target.name} is not connected for this account")

    access = _fresh_access_token(db, conn, target)
    try:
        _sync_identity(db, conn, target, access)
        if target.key == "procore":
            if not conn.external_id:
                raise HTTPException(status_code=400, detail="Procore account has no accessible company on this token")
            projects = remote.fetch_procore_projects(access, conn.external_id)
        elif target.key == "autodesk":
            if not conn.external_id:
                raise HTTPException(status_code=400, detail="No Autodesk Construction Cloud hub is accessible with this account")
            projects = remote.fetch_autodesk_projects(access, conn.external_id)
        elif target.key == "quickbooks":
            if not conn.external_id:
                raise HTTPException(status_code=400, detail="QuickBooks realmId missing; reconnect QuickBooks")
            projects = remote.fetch_quickbooks_companies(access, conn.external_id)
        elif target.key == "msproject":
            projects = remote.fetch_msproject_user(access)
        else:
            raise HTTPException(status_code=400, detail=f"{target.name} does not have a self-serve API connector ({target.auth})")
    except remote.RemoteError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    conn.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "provider": target.key,
        "account": conn.external_name,
        "count": len(projects),
        "projects": projects,
        "synced_at": conn.last_synced_at.isoformat(),
    }


# ------------------------------------------------- custom integrations (webhooks)

from pydantic import BaseModel, Field  # noqa: E402
from ..models import OutboundWebhook  # noqa: E402
from ..integrations import webhooks as webhook_dispatch  # noqa: E402


class WebhookIn(BaseModel):
    url: str = Field(min_length=10, max_length=500, pattern=r"^https?://")
    events: str = Field(default="report.generated", max_length=200)
    secret: Optional[str] = Field(default=None, max_length=120)


def _hook_dict(h: OutboundWebhook) -> Dict:
    return {
        "id": h.id,
        "url": h.url,
        "events": h.events,
        "has_secret": bool(h.secret),
        "active": bool(h.active),
        "created_at": h.created_at.isoformat() if h.created_at else None,
        "last_sent_at": h.last_sent_at.isoformat() if h.last_sent_at else None,
        "last_status": h.last_status,
    }


@router.get("/webhooks")
def list_webhooks(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List the user's custom outbound webhooks."""
    rows = (
        db.query(OutboundWebhook)
        .filter(OutboundWebhook.user_id == current_user.id)
        .order_by(OutboundWebhook.created_at.desc())
        .all()
    )
    return {
        "available_events": ["report.generated", "waste.logged"],
        "webhooks": [_hook_dict(h) for h in rows],
    }


@router.post("/webhooks")
def create_webhook(
    body: WebhookIn,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Register a custom integration: we POST JSON to your URL on each event."""
    hook = OutboundWebhook(
        user_id=current_user.id,
        url=body.url.strip(),
        events=(body.events or "report.generated").strip(),
        secret=(body.secret or None),
    )
    db.add(hook)
    db.commit()
    db.refresh(hook)
    return {"status": "success", "webhook": _hook_dict(hook)}


@router.delete("/webhooks/{webhook_id}")
def delete_webhook(
    webhook_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    hook = (
        db.query(OutboundWebhook)
        .filter(OutboundWebhook.id == webhook_id, OutboundWebhook.user_id == current_user.id)
        .first()
    )
    if not hook:
        raise HTTPException(status_code=404, detail="Webhook not found")
    db.delete(hook)
    db.commit()
    return {"status": "success", "deleted": webhook_id}


@router.post("/webhooks/{webhook_id}/test")
def test_webhook(
    webhook_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Send a test ping to the webhook and report the HTTP status returned."""
    hook = (
        db.query(OutboundWebhook)
        .filter(OutboundWebhook.id == webhook_id, OutboundWebhook.user_id == current_user.id)
        .first()
    )
    if not hook:
        raise HTTPException(status_code=404, detail="Webhook not found")
    status = webhook_dispatch._post_one(
        hook,
        "ping",
        {"message": "Lean AI Construction webhook test", "user": current_user.email},
        db,
    )
    db.commit()
    return {
        "status": "success" if 200 <= status < 300 else "failed",
        "http_status": status,
        "delivered": 200 <= status < 300,
    }

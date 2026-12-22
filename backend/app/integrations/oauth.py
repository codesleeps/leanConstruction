"""OAuth2 connector registry for third-party construction tools.

Each provider entry describes how to obtain a user access token for that
vendor's public API. Providers without a self-serve public API are listed with
auth="partner" or "enterprise" so the catalog reports honest status instead of
pretending a connector can be switched on.

Credential env vars are read at call time (never stored in code).
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import os
import logging
import requests

logger = logging.getLogger(__name__)

OAUTH_TIMEOUT = 20


class OAuthError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class Provider:
    key: str
    name: str
    logo: str
    # oauth2 = self-serve OAuth app; alias = use another connector's auth;
    # partner = vendor partner programme required; unavailable = no public API
    auth: str
    authorize_url: Optional[str] = None
    token_url: Optional[str] = None
    scopes: str = ""
    client_id_env: str = ""
    client_secret_env: str = ""
    tenant_env: str = ""  # for multi-tenant IdPs (Microsoft)
    token_auth: str = "body"  # "body" = client creds in form; "basic" = HTTP Basic
    extra_authorize_params: Dict[str, str] = field(default_factory=dict)
    api_base: str = ""
    docs_url: str = ""
    alias_of: Optional[str] = None
    note: str = ""


PROVIDERS: Dict[str, Provider] = {
    "procore": Provider(
        key="procore",
        name="Procore",
        logo="/integrated_tools_logo/procore.webp",
        auth="oauth2",
        authorize_url="https://login.procore.com/oauth/authorize",
        token_url="https://login.procore.com/oauth/token",
        client_id_env="PROCORE_CLIENT_ID",
        client_secret_env="PROCORE_CLIENT_SECRET",
        api_base="https://api.procore.com",
        docs_url="https://developers.procore.com/documentation/introduction",
        note="Procore OAuth app. Create one (with a sandbox company) at developers.procore.com.",
    ),
    "autodesk": Provider(
        key="autodesk",
        name="Autodesk Construction Cloud (BIM 360 / ACC)",
        logo="/integrated_tools_logo/autodesk.webp",
        auth="oauth2",
        authorize_url="https://developer.api.autodesk.com/authentication/v2/authorize",
        token_url="https://developer.api.autodesk.com/authentication/v2/token",
        scopes="data:read data:write account:read user:read",
        client_id_env="AUTODESK_CLIENT_ID",
        client_secret_env="AUTODESK_CLIENT_SECRET",
        token_auth="basic",
        api_base="https://developer.api.autodesk.com",
        docs_url="https://aps.autodesk.com/en/docs/acc/v1/overview/",
        note="Autodesk Platform Services (APS) app with ACC/BIM 360 APIs enabled.",
    ),
    "plangrid": Provider(
        key="plangrid",
        name="PlanGrid",
        logo="/integrated_tools_logo/plangrid-logo.webp",
        auth="alias",
        alias_of="autodesk",
        note="PlanGrid data now lives in Autodesk Construction Cloud; the Autodesk connector covers it.",
    ),
    "quickbooks": Provider(
        key="quickbooks",
        name="QuickBooks Online",
        logo="/integrated_tools_logo/intuit-quickbooks.webp",
        auth="oauth2",
        authorize_url="https://appcenter.intuit.com/connect/oauth2",
        token_url="https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
        scopes="com.intuit.quickbooks.accounting",
        client_id_env="QUICKBOOKS_CLIENT_ID",
        client_secret_env="QUICKBOOKS_CLIENT_SECRET",
        token_auth="basic",
        api_base="https://quickbooks.api.intuit.com",
        docs_url="https://developer.intuit.com/app/developer/qbo/docs/get-started",
        note="Intuit developer app (Accounting scope) with a QuickBooks sandbox company.",
    ),
    "msproject": Provider(
        key="msproject",
        name="Microsoft Project",
        logo="/integrated_tools_logo/microsoft-project.webp",
        auth="oauth2",
        authorize_url="https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize",
        token_url="https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
        scopes="offline_access User.Read",
        client_id_env="MS_CLIENT_ID",
        client_secret_env="MS_CLIENT_SECRET",
        tenant_env="MS_TENANT_ID",
        api_base="https://graph.microsoft.com/v1.0",
        docs_url="https://learn.microsoft.com/en-us/graph/api/resources/project-programming",
        note="Entra ID app registration. Project roadmap data is exposed via Microsoft Graph.",
    ),
    "primavera": Provider(
        key="primavera",
        name="Oracle Primavera P6",
        logo="/integrated_tools_logo/Primavera-P6.webp",
        auth="enterprise",
        docs_url="https://docs.oracle.com/en/industries/construction-engineering/primavera-p6/",
        note="P6 EPPM REST API requires an Oracle P6 EPPM licence and customer-provisioned gateway.",
    ),
    "bluebeam": Provider(
        key="bluebeam",
        name="Bluebeam",
        logo="/integrated_tools_logo/Bluebeam.webp",
        auth="unavailable",
        docs_url="https://www.bluebeam.com/",
        note="Bluebeam has no public API; integrations run through their partner programme.",
    ),
    "sage": Provider(
        key="sage",
        name="Sage",
        logo="/integrated_tools_logo/sage.webp",
        auth="partner",
        docs_url="https://developer.sage.com/",
        note="Sage 300 CRE API access is granted through the Sage developer partner programme.",
    ),
}


def get_provider(key: str) -> Optional[Provider]:
    return PROVIDERS.get((key or "").lower())


def list_providers() -> List[Provider]:
    return list(PROVIDERS.values())


def resolve_connectable(provider: Provider) -> Provider:
    """Follow alias_of so PlanGrid resolves to the Autodesk connector."""
    seen = set()
    while provider.alias_of and provider.key not in seen:
        seen.add(provider.key)
        target = PROVIDERS.get(provider.alias_of)
        if not target:
            break
        provider = target
    return provider


def _tenant(provider: Provider) -> str:
    tenant = os.getenv(provider.tenant_env, "common") if provider.tenant_env else "common"
    return tenant or "common"


def is_configured(provider: Provider) -> bool:
    provider = resolve_connectable(provider)
    if provider.auth != "oauth2":
        return False
    cid = os.getenv(provider.client_id_env)
    secret = os.getenv(provider.client_secret_env)
    return bool(cid and secret)


def _url(template: str, provider: Provider) -> str:
    return template.format(tenant=_tenant(provider)) if "{tenant}" in template else template


def build_authorize_url(provider: Provider, state: str, redirect_uri: str) -> str:
    provider = resolve_connectable(provider)
    if provider.auth != "oauth2":
        raise OAuthError(f"{provider.name} does not use self-serve OAuth ({provider.auth})", 400)
    if not is_configured(provider):
        missing = [env for env in (provider.client_id_env, provider.client_secret_env) if not os.getenv(env)]
        raise OAuthError(f"{provider.name} is not configured on the server: set {', '.join(missing)}", 503)
    params = {
        "client_id": os.getenv(provider.client_id_env),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "state": state,
    }
    if provider.scopes:
        params["scope"] = provider.scopes
    params.update(provider.extra_authorize_params)
    from urllib.parse import urlencode
    return f"{_url(provider.authorize_url, provider)}?{urlencode(params)}"


def _token_request(provider: Provider, data: Dict[str, str]) -> Dict:
    provider = resolve_connectable(provider)
    url = _url(provider.token_url, provider)
    cid = os.getenv(provider.client_id_env)
    secret = os.getenv(provider.client_secret_env)
    headers = {"Accept": "application/json"}
    body = dict(data)
    if provider.token_auth == "basic":
        import base64
        raw = f"{cid}:{secret}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(raw).decode()
    else:
        body["client_id"] = cid
        body["client_secret"] = secret
    try:
        resp = requests.post(url, data=body, headers=headers, timeout=OAUTH_TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise OAuthError(f"token endpoint unreachable: {exc}", 502)
    try:
        payload = resp.json()
    except ValueError:
        payload = {"error": resp.text[:300]}
    if resp.status_code >= 400 or payload.get("error"):
        detail = payload.get("error_description") or payload.get("error") or payload
        raise OAuthError(f"token exchange failed ({resp.status_code}): {detail}", 400)
    if not payload.get("access_token"):
        raise OAuthError("token endpoint returned no access_token", 400)
    return payload


def exchange_code(provider: Provider, code: str, redirect_uri: str) -> Dict:
    provider = resolve_connectable(provider)
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    return _token_request(provider, data)


def refresh_access_token(provider: Provider, refresh_token: str, redirect_uri: Optional[str] = None) -> Dict:
    provider = resolve_connectable(provider)
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    # RFC 6749 s6: redirect_uri must be repeated when it was sent at authorization.
    if redirect_uri:
        data["redirect_uri"] = redirect_uri
    return _token_request(provider, data)


def missing_env(provider: Provider) -> List[str]:
    provider = resolve_connectable(provider)
    if provider.auth != "oauth2":
        return []
    return [env for env in (provider.client_id_env, provider.client_secret_env) if not os.getenv(env)]

"""Remote API calls for connected integrations.

Each fetch_* function takes a decrypted access token and the stored external
account id, and returns a normalised list of remote resources.
"""
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)
TIMEOUT = 20


class RemoteError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _get(url: str, token: str, params: Optional[Dict] = None, headers: Optional[Dict] = None) -> Dict:
    h = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if headers:
        h.update(headers)
    try:
        resp = requests.get(url, headers=h, params=params, timeout=TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise RemoteError(f"request failed: {exc}", 502)
    if resp.status_code == 401:
        raise RemoteError("vendor rejected the access token (401)", 401)
    if resp.status_code >= 400:
        raise RemoteError(f"vendor returned {resp.status_code}: {resp.text[:200]}", 502)
    try:
        return resp.json()
    except ValueError:
        raise RemoteError("vendor returned non-JSON response", 502)


# ---------------------------------------------------------------- Procore

def procore_company_id(token: str) -> Optional[Dict]:
    data = _get("https://api.procore.com/rest/v1.0/companies", token)
    companies = data if isinstance(data, list) else data.get("data", [])
    if not companies:
        return None
    first = companies[0]
    return {"id": str(first.get("id")), "name": first.get("name") or first.get("company_name")}


def fetch_procore_projects(token: str, company_id: str) -> List[Dict]:
    data = _get(
        "https://api.procore.com/rest/v1.0/projects",
        token,
        params={"company_id": company_id, "per_page": 100},
    )
    projects = data if isinstance(data, list) else data.get("data", [])
    return [
        {
            "id": str(p.get("id")),
            "name": p.get("name") or p.get("project_name") or str(p.get("id")),
            "status": "active" if p.get("active") else "inactive",
            "raw_keys": sorted(p.keys())[:12],
        }
        for p in projects
    ]


# ---------------------------------------------------------------- Autodesk (ACC / BIM 360)

def autodesk_first_hub(token: str) -> Optional[Dict]:
    data = _get("https://developer.api.autodesk.com/project/v1/hubs", token)
    hubs = data.get("data", [])
    if not hubs:
        return None
    hub = hubs[0]
    return {
        "id": hub.get("id"),
        "name": (hub.get("attributes") or {}).get("name") or hub.get("id"),
    }


def fetch_autodesk_projects(token: str, hub_id: str) -> List[Dict]:
    from urllib.parse import quote
    data = _get(
        f"https://developer.api.autodesk.com/project/v1/hubs/{quote(hub_id, safe='')}/projects",
        token,
        params={"page[limit]": 100},
    )
    return [
        {
            "id": p.get("id"),
            "name": (p.get("attributes") or {}).get("name") or p.get("id"),
            "status": (p.get("attributes") or {}).get("extension", {}).get("type"),
        }
        for p in data.get("data", [])
    ]


# ---------------------------------------------------------------- QuickBooks

def fetch_quickbooks_companies(token: str, realm_id: str) -> List[Dict]:
    data = _get(
        f"https://quickbooks.api.intuit.com/v3/company/{realm_id}/companyinfo/{realm_id}",
        token,
    )
    info = (data or {}).get("CompanyInfo") or {}
    if not info:
        return []
    return [
        {
            "id": str(info.get("Id") or realm_id),
            "name": info.get("CompanyName") or f"QuickBooks company {realm_id}",
            "status": info.get("FullyQualifiedName") or "",
        }
    ]


# ---------------------------------------------------------------- Microsoft Project (Graph)

def fetch_msproject_user(token: str) -> List[Dict]:
    data = _get("https://graph.microsoft.com/v1.0/me", token)
    return [
        {
            "id": str(data.get("id") or "me"),
            "name": data.get("displayName") or data.get("userPrincipalName") or "Microsoft account",
            "status": data.get("userPrincipalName") or "",
        }
    ]

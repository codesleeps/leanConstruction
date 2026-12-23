"""Fuel reconciliation: litres delivered to each bowser vs litres plant hours account for.

Everything comes from the user's own uploaded CSVs — no vendor API, nothing written
to disk (files are parsed in memory).

Two inputs:
  deliveries.csv  date, bowser, litres[, invoice, supplier]
  usage.csv       date, bowser, plant, hours, burn_rate_lph

Reconciliation per bowser over a date window:
  delivered_litres   = sum(litres)
  accounted_litres   = sum(hours * burn_rate_lph)
  unaccounted_litres = delivered - accounted
  unaccounted_pct    = unaccounted / delivered * 100

A positive variance beyond the threshold means fuel was drawn that no plant hours
explain. A negative variance means recorded usage exceeds recorded deliveries —
check the delivery log or the burn rates.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from ..models import FuelDelivery, FuelUsage, Project

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20000
ALLOWED_EXTENSIONS = {".csv"}
DEFAULT_THRESHOLD_PCT = 2.0

DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d/%m/%y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
)


class FuelImportError(Exception):
    """User-facing validation error (maps to an HTTP status + detail)."""

    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


FIELD_SYNONYMS: Dict[str, Dict[str, List[str]]] = {
    "deliveries": {
        "date": ["date", "delivered", "delivery date", "delivered date", "dely date", "delivery"],
        "bowser": ["bowser", "tank", "tanker", "bowser id", "tank id", "bowser no", "tank no", "bowser ref", "tank ref"],
        "litres": ["litres", "liters", "litres delivered", "liters delivered", "quantity", "qty", "volume", "volume l", "litres l"],
        "invoice": ["invoice", "invoice no", "invoice number", "delivery note", "dely note", "dely no", "ref", "reference"],
        "supplier": ["supplier", "vendor", "source"],
    },
    "usage": {
        "date": ["date", "day", "reading date", "used", "used date"],
        "bowser": ["bowser", "tank", "tanker", "bowser id", "tank id", "bowser no", "tank no", "source bowser"],
        "plant": ["plant", "plant item", "machine", "asset", "asset id", "equipment", "item", "fleet no", "plant no"],
        "hours": ["hours", "engine hours", "hours run", "hrs", "operating hours", "hours worked"],
        "burn_rate_lph": ["burn rate", "burn rate lph", "lph", "l/hr", "l/h", "litres per hour", "liters per hour", "consumption rate", "rate lph"],
    },
}

REQUIRED = {
    "deliveries": ("date", "bowser", "litres"),
    "usage": ("date", "bowser", "plant", "hours", "burn_rate_lph"),
}


def _normalise_header(value) -> str:
    text = "" if value is None else str(value)
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9%/]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _resolve_columns(header_row: List[str], kind: str) -> Dict[str, int]:
    norm = [_normalise_header(c) for c in header_row]
    mapping: Dict[str, int] = {}
    used = set()
    for logical, synonyms in FIELD_SYNONYMS[kind].items():
        for syn in synonyms:
            if syn in norm:
                idx = norm.index(syn)
                if idx not in used:
                    mapping[logical] = idx
                    used.add(idx)
                break
    missing = [f for f in REQUIRED[kind] if f not in mapping]
    if missing:
        raise FuelImportError(
            f"The file is missing required column(s): {', '.join(missing)}. "
            + _template_hint(kind)
        )
    return mapping


def _template_hint(kind: str) -> str:
    if kind == "deliveries":
        return "Expected: date, bowser, litres, invoice, supplier."
    return "Expected: date, bowser, plant, hours, burn_rate_lph."


def _parse_date(value) -> Optional[date]:
    text = ("" if value is None else str(value)).strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_number(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("£", "")
    text = re.sub(r"[^0-9.\-]", "", text)
    if text in ("", "-", ".", "-."):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _read_csv_rows(data: bytes) -> List[List[str]]:
    text = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise FuelImportError("Could not read the file — save it as UTF-8 or CSV and try again.")
    sample = text[:4096]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        pass
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    # Trim trailing blank rows and columns
    while rows and not any((c or "").strip() for c in rows[-1]):
        rows.pop()
    if len(rows) > MAX_ROWS + 1:
        raise FuelImportError(
            f"Too many rows — maximum is {MAX_ROWS}. Split the file by month.", status_code=413
        )
    return rows


def _cell(row: List[str], idx: int) -> str:
    return row[idx].strip() if idx < len(row) and row[idx] is not None else ""


@dataclass
class ParsedFuel:
    rows_read: int = 0
    rows: List[dict] = field(default_factory=list)
    skipped: List[dict] = field(default_factory=list)


def parse_fuel_deliveries(data: bytes) -> ParsedFuel:
    raw = _read_csv_rows(data)
    if not raw:
        raise FuelImportError("The uploaded file is empty")
    if len(raw) < 2:
        raise FuelImportError("The file has a header row but no data rows")
    cols = _resolve_columns(raw[0], "deliveries")
    out = ParsedFuel()
    for i, row in enumerate(raw[1:], start=2):
        if not any((c or "").strip() for c in row):
            continue
        out.rows_read += 1
        day = _parse_date(_cell(row, cols["date"]))
        bowser = _cell(row, cols["bowser"])
        litres = _parse_number(_cell(row, cols["litres"]))
        reason = None
        if day is None:
            reason = "date could not be read (use YYYY-MM-DD or DD/MM/YYYY)"
        elif not bowser:
            reason = "bowser is blank"
        elif litres is None or litres <= 0:
            reason = "litres must be a positive number"
        if reason:
            out.skipped.append({"row": i, "reason": reason})
            continue
        out.rows.append(
            {
                "delivered_on": day,
                "bowser": bowser,
                "litres": litres,
                "invoice_no": _cell(row, cols["invoice"]) or None if "invoice" in cols else None,
                "supplier": _cell(row, cols["supplier"]) or None if "supplier" in cols else None,
            }
        )
    return out


def parse_fuel_usage(data: bytes) -> ParsedFuel:
    raw = _read_csv_rows(data)
    if not raw:
        raise FuelImportError("The uploaded file is empty")
    if len(raw) < 2:
        raise FuelImportError("The file has a header row but no data rows")
    cols = _resolve_columns(raw[0], "usage")
    out = ParsedFuel()
    for i, row in enumerate(raw[1:], start=2):
        if not any((c or "").strip() for c in row):
            continue
        out.rows_read += 1
        day = _parse_date(_cell(row, cols["date"]))
        bowser = _cell(row, cols["bowser"])
        plant = _cell(row, cols["plant"])
        hours = _parse_number(_cell(row, cols["hours"]))
        rate = _parse_number(_cell(row, cols["burn_rate_lph"]))
        reason = None
        if day is None:
            reason = "date could not be read (use YYYY-MM-DD or DD/MM/YYYY)"
        elif not bowser:
            reason = "bowser is blank"
        elif not plant:
            reason = "plant is blank"
        elif hours is None or hours < 0:
            reason = "hours must be zero or a positive number"
        elif rate is None or rate <= 0:
            reason = "burn rate must be a positive number (L/h)"
        if reason:
            out.skipped.append({"row": i, "reason": reason})
            continue
        out.rows.append(
            {
                "used_on": day,
                "bowser": bowser,
                "plant": plant,
                "hours": hours,
                "burn_rate_lph": rate,
            }
        )
    return out


def _get_project(db: Session, user, project_id: int) -> Project:
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == user.id)
        .first()
    )
    if not project:
        raise FuelImportError("Project not found", status_code=404)
    return project


def import_deliveries(
    db: Session, *, user, project_id: int, data: bytes, mode: str = "replace"
) -> dict:
    project = _get_project(db, user, project_id)
    parsed = parse_fuel_deliveries(data)
    if mode not in ("replace", "append"):
        raise FuelImportError("mode must be 'replace' or 'append'")
    deleted = 0
    if mode == "replace":
        deleted = (
            db.query(FuelDelivery)
            .filter(FuelDelivery.project_id == project.id)
            .delete(synchronize_session=False)
        )
    for row in parsed.rows:
        db.add(FuelDelivery(project_id=project.id, **row))
    db.commit()
    return {
        "project_id": project.id,
        "project_name": project.name,
        "kind": "deliveries",
        "mode": mode,
        "rows_read": parsed.rows_read,
        "rows_imported": len(parsed.rows),
        "rows_deleted": deleted,
        "skipped": parsed.skipped,
        "warnings": [],
    }


def import_usage(
    db: Session, *, user, project_id: int, data: bytes, mode: str = "replace"
) -> dict:
    project = _get_project(db, user, project_id)
    parsed = parse_fuel_usage(data)
    if mode not in ("replace", "append"):
        raise FuelImportError("mode must be 'replace' or 'append'")
    deleted = 0
    if mode == "replace":
        deleted = (
            db.query(FuelUsage)
            .filter(FuelUsage.project_id == project.id)
            .delete(synchronize_session=False)
        )
    for row in parsed.rows:
        db.add(FuelUsage(project_id=project.id, **row))
    db.commit()
    return {
        "project_id": project.id,
        "project_name": project.name,
        "kind": "usage",
        "mode": mode,
        "rows_read": parsed.rows_read,
        "rows_imported": len(parsed.rows),
        "rows_deleted": deleted,
        "skipped": parsed.skipped,
        "warnings": [],
    }


def _key(bowser: str) -> str:
    return re.sub(r"\s+", " ", (bowser or "").strip()).upper()


def _pct(part: float, whole: float) -> Optional[float]:
    if whole == 0:
        return None
    return round(part / whole * 100.0, 2)


def reconcile(
    db: Session,
    *,
    user,
    project_id: int,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    threshold_pct: float = DEFAULT_THRESHOLD_PCT,
) -> dict:
    """Per-bowser fuel reconciliation for a project over an optional date window."""
    project = _get_project(db, user, project_id)
    if from_date and to_date and from_date > to_date:
        raise FuelImportError("from_date must be on or before to_date")
    if threshold_pct < 0:
        raise FuelImportError("threshold_pct cannot be negative")

    dq = db.query(FuelDelivery).filter(FuelDelivery.project_id == project.id)
    uq = db.query(FuelUsage).filter(FuelUsage.project_id == project.id)
    if from_date:
        dq = dq.filter(FuelDelivery.delivered_on >= from_date)
        uq = uq.filter(FuelUsage.used_on >= from_date)
    if to_date:
        dq = dq.filter(FuelDelivery.delivered_on <= to_date)
        uq = uq.filter(FuelUsage.used_on <= to_date)
    deliveries = dq.all()
    usages = uq.all()

    buckets: Dict[str, dict] = {}

    def bucket(name: str) -> dict:
        k = _key(name)
        if k not in buckets:
            buckets[k] = {
                "bowser": name.strip(),
                "delivered_litres": 0.0,
                "accounted_litres": 0.0,
                "deliveries": 0,
                "usage_rows": 0,
                "plants": set(),
                "first_date": None,
                "last_date": None,
            }
        return buckets[k]

    for d in deliveries:
        b = bucket(d.bowser)
        b["delivered_litres"] += float(d.litres or 0)
        b["deliveries"] += 1
        if b["first_date"] is None or d.delivered_on < b["first_date"]:
            b["first_date"] = d.delivered_on
        if b["last_date"] is None or d.delivered_on > b["last_date"]:
            b["last_date"] = d.delivered_on

    for u in usages:
        b = bucket(u.bowser)
        b["accounted_litres"] += float(u.hours or 0) * float(u.burn_rate_lph or 0)
        b["usage_rows"] += 1
        b["plants"].add(u.plant)
        if b["first_date"] is None or u.used_on < b["first_date"]:
            b["first_date"] = u.used_on
        if b["last_date"] is None or u.used_on > b["last_date"]:
            b["last_date"] = u.used_on

    rows = []
    total_delivered = 0.0
    total_accounted = 0.0
    flagged = 0
    for k in sorted(buckets):
        b = buckets[k]
        delivered = round(b["delivered_litres"], 1)
        accounted = round(b["accounted_litres"], 1)
        unaccounted = round(delivered - accounted, 1)
        pct = _pct(unaccounted, delivered) if delivered > 0 else _pct(unaccounted, accounted)
        if b["usage_rows"] == 0:
            status = "no_usage_data"
        elif pct is None:
            status = "ok"
        elif pct > threshold_pct:
            status = "variance"
        elif pct < -threshold_pct:
            status = "usage_exceeds_deliveries"
        else:
            status = "ok"
        is_flagged = status != "ok"
        if is_flagged:
            flagged += 1
        total_delivered += b["delivered_litres"]
        total_accounted += b["accounted_litres"]
        rows.append(
            {
                "bowser": b["bowser"],
                "delivered_litres": delivered,
                "accounted_litres": accounted,
                "unaccounted_litres": unaccounted,
                "unaccounted_pct": pct,
                "deliveries": b["deliveries"],
                "usage_rows": b["usage_rows"],
                "plants": sorted(b["plants"]),
                "first_date": b["first_date"].isoformat() if b["first_date"] else None,
                "last_date": b["last_date"].isoformat() if b["last_date"] else None,
                "status": status,
                "flagged": is_flagged,
            }
        )

    td = round(total_delivered, 1)
    ta = round(total_accounted, 1)
    tu = round(td - ta, 1)
    return {
        "project_id": project.id,
        "project_name": project.name,
        "from_date": from_date.isoformat() if from_date else None,
        "to_date": to_date.isoformat() if to_date else None,
        "threshold_pct": threshold_pct,
        "totals": {
            "delivered_litres": td,
            "accounted_litres": ta,
            "unaccounted_litres": tu,
            "unaccounted_pct": _pct(tu, td) if td > 0 else None,
            "flagged_bowsers": flagged,
            "bowsers": len(rows),
        },
        "bowsers": rows,
    }

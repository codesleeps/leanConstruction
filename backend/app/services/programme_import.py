"""Parse and import construction programme files (CSV / XLSX) into Project + Task rows.

Everything imported here comes from the user's own uploaded file — no vendor API
is contacted and nothing is written to disk (files are parsed in memory).

Public entry point: `import_programme(db, user=..., data=..., filename=..., ...)`.
Parsing helpers are pure functions so they are easy to test.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from ..models import Project, Task

# ----------------------------------------------------------------- limits

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ROWS = 5000
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xlsm"}
XLSX_EXTENSIONS = {".xlsx", ".xlsm"}

# Guard against a pathological sheet/CSV before trimming trailing blanks.
_RAW_ROW_HARD_CAP = MAX_ROWS + 500


class ProgrammeImportError(Exception):
    """User-facing validation error (maps to an HTTP status + detail)."""

    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


# ----------------------------------------------------------- header mapping

# Accepted column headers per field (compared after normalisation).
FIELD_SYNONYMS: Dict[str, List[str]] = {
    "name": ["name", "task", "task name", "activity", "activity name"],
    "start": ["start", "start date", "begin", "planned start"],
    "end": ["end", "finish", "end date", "finish date", "planned end"],
    "progress": ["progress", "% complete", "complete", "percent complete"],
    "status": ["status"],
    "priority": ["priority"],
    # Only hour-based headers; duration in days is deliberately ignored.
    "est_hours": ["estimated hours", "est hours", "hours"],
    "notes": ["notes", "wbs", "wbs code"],
    # `description` is handled specially below: name fallback or notes.
}


def _normalise_header(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9%]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def resolve_columns(header_row: List[Any]) -> Dict[str, int]:
    """Map logical fields -> column index using case/space-insensitive synonyms."""
    norm_headers = [_normalise_header(cell) for cell in header_row]
    mapping: Dict[str, int] = {}
    used = set()

    for field_name, synonyms in FIELD_SYNONYMS.items():
        for synonym in synonyms:
            if synonym in norm_headers:
                idx = norm_headers.index(synonym)
                if idx not in used:
                    mapping[field_name] = idx
                    used.add(idx)
                break

    # `description`: only becomes the name column if no name column was found;
    # otherwise it feeds notes (unless an explicit notes column exists).
    if "description" in norm_headers:
        idx = norm_headers.index("description")
        if idx not in used:
            if "name" not in mapping:
                mapping["name"] = idx
                used.add(idx)
            elif "notes" not in mapping:
                mapping["notes"] = idx
                used.add(idx)

    if "name" not in mapping:
        raise ProgrammeImportError(
            "No task name column found. Expected a header such as 'name', 'task', "
            "'activity' or 'description'."
        )
    return mapping


# ------------------------------------------------------------ value parsers

def _parse_date(value: Any) -> Tuple[Optional[date], Optional[str]]:
    """Parse a date cell. Returns (date, error_reason); blank -> (None, None)."""
    if value is None:
        return None, None
    if isinstance(value, datetime):
        return value.date(), None
    if isinstance(value, date):
        return value, None
    text = str(value).strip()
    if not text:
        return None, None

    # ISO datetime prefix, e.g. "2026-03-04 00:00:00"
    iso_prefix = re.match(r"^(\d{4}-\d{2}-\d{2})[T ]", text)
    if iso_prefix:
        try:
            return datetime.strptime(iso_prefix.group(1), "%Y-%m-%d").date(), None
        except ValueError:
            pass

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date(), None
        except ValueError:
            continue
    return None, "unparseable date"


def _parse_progress(value: Any) -> Tuple[Optional[float], Optional[str]]:
    """Normalise progress to 0-100.

    Accepts 45, "45%", 0.45 (fraction) -> 45. Out-of-range values are clamped.
    """
    if value is None:
        return None, None
    if isinstance(value, bool):
        return None, "unparseable progress"
    if isinstance(value, (int, float)):
        number = float(value)
        percent = number * 100 if 0 < number <= 1 else number
        return _clamp_percent(percent), None

    text = str(value).strip()
    if not text:
        return None, None
    had_percent = text.endswith("%")
    if had_percent:
        text = text[:-1].strip()
    try:
        number = float(text)
    except ValueError:
        return None, "unparseable progress"
    if had_percent:
        percent = number
    elif 0 < number <= 1:
        percent = number * 100
    else:
        percent = number
    return _clamp_percent(percent), None


def _clamp_percent(value: float) -> float:
    value = max(0.0, min(100.0, value))
    return round(value, 2)


STATUS_MAP = {
    "pending": "pending",
    "not started": "pending",
    "not_started": "pending",
    "not-started": "pending",
    "todo": "pending",
    "to do": "pending",
    "planned": "pending",
    "in progress": "in_progress",
    "in_progress": "in_progress",
    "in-progress": "in_progress",
    "active": "in_progress",
    "ongoing": "in_progress",
    "started": "in_progress",
    "complete": "completed",
    "completed": "completed",
    "done": "completed",
    "finished": "completed",
}

PRIORITY_MAP = {
    "low": "low",
    "medium": "medium",
    "med": "medium",
    "high": "high",
}


def _parse_status(value: Any) -> Tuple[str, Optional[str]]:
    if value is None:
        return "pending", None
    raw = str(value).strip().lower()
    if not raw:
        return "pending", None
    key = re.sub(r"\s+", " ", raw)
    mapped = STATUS_MAP.get(key)
    if mapped is None:
        return "pending", f"unrecognised status '{raw}', defaulted to pending"
    return mapped, None


def _parse_priority(value: Any) -> Tuple[str, Optional[str]]:
    if value is None:
        return "medium", None
    raw = str(value).strip().lower()
    if not raw:
        return "medium", None
    mapped = PRIORITY_MAP.get(raw)
    if mapped is None:
        return "medium", f"unrecognised priority '{raw}', defaulted to medium"
    return mapped, None


def _parse_hours(value: Any) -> Tuple[Optional[float], Optional[str]]:
    if value is None:
        return None, None
    text = str(value).strip()
    if not text:
        return None, None
    try:
        return float(text), None
    except ValueError:
        return None, "unparseable hours"


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value).strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


# --------------------------------------------------------------- file reads

def _decode_csv(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ProgrammeImportError("Could not decode the CSV file as text")


def _read_csv_rows(data: bytes) -> List[List[Any]]:
    text = _decode_csv(data)
    rows: List[List[Any]] = []
    reader = csv.reader(io.StringIO(text, newline=""))
    for row in reader:
        rows.append(row)
        if len(rows) > _RAW_ROW_HARD_CAP:
            raise ProgrammeImportError(
                f"File has more than {MAX_ROWS} data rows (maximum is {MAX_ROWS})",
                status_code=400,
            )
    return rows


def _read_xlsx_rows(data: bytes) -> List[List[Any]]:
    try:
        from openpyxl import load_workbook
    except ImportError:  # pragma: no cover - deployment issue
        raise ProgrammeImportError(
            "Excel import is not available on this server (openpyxl is not installed).",
            status_code=500,
        )
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise ProgrammeImportError(
            "Could not read the Excel file — check that it is a valid .xlsx workbook."
        )
    try:
        sheet = workbook.worksheets[0]
        rows: List[List[Any]] = []
        for row in sheet.iter_rows(values_only=True):
            rows.append(list(row))
            if len(rows) > _RAW_ROW_HARD_CAP:
                raise ProgrammeImportError(
                    f"File has more than {MAX_ROWS} data rows (maximum is {MAX_ROWS})",
                    status_code=400,
                )
        return rows
    finally:
        workbook.close()


# ----------------------------------------------------------------- parsing

@dataclass
class ParsedRow:
    row_number: int
    name: str
    start_date: Optional[date]
    end_date: Optional[date]
    progress: Optional[float]
    status: str
    priority: str
    est_hours: Optional[float]
    notes: Optional[str]


@dataclass
class ParsedProgramme:
    rows: List[ParsedRow] = field(default_factory=list)
    rows_read: int = 0
    skipped: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)


def parse_programme(data: bytes, filename: str) -> ParsedProgramme:
    """Parse the uploaded bytes into normalised rows (no DB access, nothing on disk)."""
    extension = Path(filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ProgrammeImportError(
            "Unsupported file type. Upload a .csv, .xlsx or .xlsm programme file."
        )
    if len(data) > MAX_FILE_BYTES:
        raise ProgrammeImportError("File is too large — maximum size is 5 MB", status_code=413)
    if not data:
        raise ProgrammeImportError("The uploaded file is empty")

    raw_rows = _read_xlsx_rows(data) if extension in XLSX_EXTENSIONS else _read_csv_rows(data)

    # Drop trailing blank rows and rows with no cells at all.
    while raw_rows and all(_is_blank(cell) for cell in raw_rows[-1]):
        raw_rows.pop()
    if not raw_rows:
        raise ProgrammeImportError("The uploaded file has no header row")
    if len(raw_rows) > MAX_ROWS + 1:
        raise ProgrammeImportError(
            f"File has more than {MAX_ROWS} data rows (maximum is {MAX_ROWS})",
            status_code=400,
        )

    header_row = raw_rows[0]
    columns = resolve_columns(header_row)

    parsed = ParsedProgramme()
    if "start" not in columns:
        parsed.warnings.append(
            {"row": 1, "field": "start", "reason": "no start date column found in file"}
        )
    if "end" not in columns:
        parsed.warnings.append(
            {"row": 1, "field": "end", "reason": "no end date column found in file"}
        )

    def cell(raw: List[Any], field_name: str) -> Any:
        idx = columns.get(field_name)
        if idx is None or idx >= len(raw):
            return None
        return raw[idx]

    for row_number, raw in enumerate(raw_rows[1:], start=2):
        if all(_is_blank(c) for c in raw):
            continue
        parsed.rows_read += 1

        name = _cell_text(cell(raw, "name")).strip()
        if not name:
            parsed.skipped.append({"row": row_number, "reason": "missing task name"})
            continue

        warnings_here: List[Dict[str, Any]] = []

        start_date = end_date = None
        if "start" in columns:
            start_date, err = _parse_date(cell(raw, "start"))
            if err:
                warnings_here.append(
                    {"row": row_number, "field": "start", "reason": f"{err} value ignored"}
                )
            elif start_date is None:
                warnings_here.append(
                    {"row": row_number, "field": "start", "reason": "missing start date"}
                )

        if "end" in columns:
            end_date, err = _parse_date(cell(raw, "end"))
            if err:
                warnings_here.append(
                    {"row": row_number, "field": "end", "reason": f"{err} value ignored"}
                )
            elif end_date is None:
                warnings_here.append(
                    {"row": row_number, "field": "end", "reason": "missing end date"}
                )

        progress = None
        if "progress" in columns:
            progress, err = _parse_progress(cell(raw, "progress"))
            if err:
                warnings_here.append(
                    {"row": row_number, "field": "progress", "reason": err}
                )

        status = "pending"
        if "status" in columns:
            status, err = _parse_status(cell(raw, "status"))
            if err:
                warnings_here.append({"row": row_number, "field": "status", "reason": err})

        priority = "medium"
        if "priority" in columns:
            priority, err = _parse_priority(cell(raw, "priority"))
            if err:
                warnings_here.append({"row": row_number, "field": "priority", "reason": err})

        est_hours = None
        if "est_hours" in columns:
            est_hours, err = _parse_hours(cell(raw, "est_hours"))
            if err:
                warnings_here.append({"row": row_number, "field": "est_hours", "reason": err})

        notes = None
        if "notes" in columns:
            notes_text = _cell_text(cell(raw, "notes"))
            notes = notes_text or None

        parsed.warnings.extend(warnings_here)
        parsed.rows.append(
            ParsedRow(
                row_number=row_number,
                name=name,
                start_date=start_date,
                end_date=end_date,
                progress=progress,
                status=status,
                priority=priority,
                est_hours=est_hours,
                notes=notes,
            )
        )

    return parsed


# ------------------------------------------------------------------ import

def _as_datetime(value: Optional[date]) -> Optional[datetime]:
    if value is None:
        return None
    return datetime.combine(value, time.min)


def import_programme(
    db: Session,
    *,
    user,
    data: bytes,
    filename: str,
    project_name: Optional[str] = None,
    mode: str = "replace",
) -> Dict[str, Any]:
    """Parse a programme file and persist it as Project + Task rows for `user`."""
    normalised_mode = (mode or "replace").strip().lower()
    if normalised_mode not in ("replace", "append"):
        raise ProgrammeImportError("mode must be 'replace' or 'append'")

    parsed = parse_programme(data, filename)

    name = (project_name or "").strip() or Path(filename or "").stem.strip() or "Imported programme"

    starts = [r.start_date for r in parsed.rows if r.start_date is not None]
    ends = [r.end_date for r in parsed.rows if r.end_date is not None]
    min_start = min(starts) if starts else None
    max_end = max(ends) if ends else None

    # Only the current user's projects are ever visible or touched.
    project = (
        db.query(Project)
        .filter(Project.name == name, Project.owner_id == user.id)
        .first()
    )
    if not project:
        project = Project(
            name=name,
            owner_id=user.id,
            status="active",
            description="Imported from an uploaded programme file",
            start_date=_as_datetime(min_start),
            end_date=_as_datetime(max_end),
        )
        db.add(project)
        db.flush()
    else:
        if project.start_date is None and min_start:
            project.start_date = _as_datetime(min_start)
        if project.end_date is None and max_end:
            project.end_date = _as_datetime(max_end)

    tasks_deleted = 0
    if normalised_mode == "replace":
        tasks_deleted = (
            db.query(Task)
            .filter(Task.project_id == project.id)
            .delete(synchronize_session=False)
        )

    tasks_created = 0
    for row in parsed.rows:
        db.add(
            Task(
                project_id=project.id,
                name=row.name,
                description=row.notes,
                status=row.status,
                priority=row.priority,
                estimated_hours=row.est_hours,
                progress=row.progress,
                start_date=row.start_date,
                end_date=row.end_date,
            )
        )
        tasks_created += 1

    db.commit()
    db.refresh(project)

    return {
        "project_id": project.id,
        "project_name": project.name,
        "mode": normalised_mode,
        "rows_read": parsed.rows_read,
        "tasks_created": tasks_created,
        "tasks_deleted": tasks_deleted,
        "skipped": parsed.skipped,
        "warnings": parsed.warnings,
    }

"""Weekly site report pack: JSON summary, PDF and Excel exports.

Mounted at /api/v1 (see app.main):
  GET /api/v1/reports/weekly?project_id=&from_date=&to_date=
  GET /api/v1/reports/weekly.pdf
  GET /api/v1/reports/weekly.xlsx

Everything in the pack is the user's own data: tasks they imported, waste they
logged, fuel deliveries and plant hours they uploaded. Nothing is modelled
across to a public project. The only assumption is the diesel carbon factor
(UK DESNZ, kg CO2e per litre) and, if a diesel price is passed, the fuel cost.
"""
from __future__ import annotations

import io
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from ..auth import get_current_active_user
from ..database import get_db
from ..models import FuelDelivery, FuelUsage, Project, Task, User, WasteLog
from ..services.fuel_reconciliation import (
    DIESEL_CO2E_KG_PER_LITRE,
    FuelImportError,
    reconcile,
)

router = APIRouter(tags=["Reports"])

NOTES = [
    "Programme figures come from the tasks you imported; PPC is the share of "
    "tasks planned to finish in the period that are marked completed.",
    "Waste figures are entries your team recorded (cost and hours as logged), "
    "not an audited or modelled allocation.",
    "Diesel carbon uses the UK DESNZ conversion factor: "
    f"{DIESEL_CO2E_KG_PER_LITRE} kg CO2e per litre.",
    "Fuel cost, where shown, is indicative: delivered litres x the diesel price "
    "entered, not an invoice total.",
]


def _window(from_date: Optional[date], to_date: Optional[date]):
    to_d = to_date or date.today()
    from_d = from_date or (to_d - timedelta(days=6))
    if from_d > to_d:
        raise FuelImportError("from_date must be on or before to_date")
    return from_d, to_d


def _owned_project(db: Session, user: User, project_id: int) -> Project:
    project = (
        db.query(Project)
        .filter(Project.id == project_id, Project.owner_id == user.id)
        .first()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _fire_report_webhooks(db, user, report: dict) -> None:
    """Notify any custom webhooks the user registered about a generated report."""
    try:
        from ..integrations.webhooks import dispatch

        dispatch(
            db,
            user.id,
            "report.generated",
            {
                "project": report.get("project"),
                "period": report.get("period"),
                "generated_at": report.get("generated_at"),
            },
        )
    except Exception:
        pass


def build_report(
    db: Session,
    *,
    user: User,
    project_id: int,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    price_per_litre: Optional[float] = None,
) -> dict:
    project = _owned_project(db, user, project_id)
    from_d, to_d = _window(from_date, to_date)
    if price_per_litre is not None and price_per_litre < 0:
        raise FuelImportError("price_per_litre cannot be negative")

    tasks = db.query(Task).filter(Task.project_id == project.id).all()
    status_counts = {"completed": 0, "in_progress": 0, "pending": 0}
    for t in tasks:
        key = (t.status or "pending").lower()
        status_counts[key if key in status_counts else "pending"] += 1

    in_period = [t for t in tasks if t.end_date and from_d <= t.end_date <= to_d]
    period_done = [t for t in in_period if (t.status or "") == "completed"]
    period_open = [t for t in in_period if (t.status or "") != "completed"]
    ppc = round(len(period_done) / len(in_period) * 100.0, 1) if in_period else None

    reason_counts: dict[str, int] = {}
    for t in period_open:
        key = (t.blocker_reason or "").strip() or "Not recorded"
        reason_counts[key] = reason_counts.get(key, 0) + 1

    start_dt = datetime(from_d.year, from_d.month, from_d.day, tzinfo=timezone.utc)
    end_dt = datetime(to_d.year, to_d.month, to_d.day, 23, 59, 59, tzinfo=timezone.utc)
    waste_rows = (
        db.query(WasteLog)
        .filter(
            WasteLog.project_id == project.id,
            WasteLog.detected_at >= start_dt,
            WasteLog.detected_at <= end_dt,
        )
        .order_by(WasteLog.detected_at.desc())
        .all()
    )
    waste_by_type: dict[str, dict] = {}
    for w in waste_rows:
        key = (w.waste_type or "other").lower()
        b = waste_by_type.setdefault(
            key, {"waste_type": key, "count": 0, "cost": 0.0, "time_hours": 0.0}
        )
        b["count"] += 1
        b["cost"] += float(w.impact_cost or 0)
        b["time_hours"] += float(w.impact_time or 0)
    waste_summary = sorted(
        waste_by_type.values(), key=lambda b: (-b["cost"], b["waste_type"])
    )
    for b in waste_summary:
        b["cost"] = round(b["cost"], 2)
        b["time_hours"] = round(b["time_hours"], 2)

    fuel_summary = None
    has_fuel = (
        db.query(FuelDelivery)
        .filter(FuelDelivery.project_id == project.id)
        .first()
        is not None
        or db.query(FuelUsage).filter(FuelUsage.project_id == project.id).first()
        is not None
    )
    if has_fuel:
        rec = reconcile(
            db,
            user=user,
            project_id=project.id,
            from_date=from_d,
            to_date=to_d,
            price_per_litre=price_per_litre,
        )
        fuel_summary = {
            "totals": rec["totals"],
            "price_per_litre": rec["price_per_litre"],
            "co2e_factor_kg_per_litre": rec["co2e_factor_kg_per_litre"],
            "bowsers": rec["bowsers"],
        }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": {"id": project.id, "name": project.name, "status": project.status},
        "branding": {
            "brand_name": getattr(user, "brand_name", None),
            "brand_color": getattr(user, "brand_color", None),
            "brand_footer": getattr(user, "brand_footer", None),
            "brand_logo_url": getattr(user, "brand_logo_url", None),
        },
        "period": {"from_date": from_d.isoformat(), "to_date": to_d.isoformat()},
        "programme": {
            "total_tasks": len(tasks),
            "completed": status_counts["completed"],
            "in_progress": status_counts["in_progress"],
            "pending": status_counts["pending"],
            "pct_complete": (
                round(status_counts["completed"] / len(tasks) * 100.0, 1)
                if tasks
                else None
            ),
            "planned_in_period": len(in_period),
            "completed_in_period": len(period_done),
            "ppc": ppc,
            "open_in_period": [
                {
                    "id": t.id,
                    "name": t.name,
                    "status": t.status,
                    "end_date": t.end_date.isoformat() if t.end_date else None,
                    "blocker_reason": t.blocker_reason,
                }
                for t in sorted(period_open, key=lambda x: (x.end_date, x.id))
            ],
            "reasons": [
                {"reason": r, "count": c}
                for r, c in sorted(reason_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
        },
        "waste": {
            "entries": len(waste_rows),
            "total_cost": round(sum(w.impact_cost or 0 for w in waste_rows), 2),
            "total_time_hours": round(sum(w.impact_time or 0 for w in waste_rows), 2),
            "by_type": waste_summary,
        },
        "fuel": fuel_summary,
        "notes": NOTES,
    }


def _filename(report: dict, ext: str) -> str:
    slug = "".join(
        ch if ch.isalnum() else "-" for ch in report["project"]["name"].lower()
    ).strip("-")
    return f"site-report-{slug or 'project'}-{report['period']['to_date']}.{ext}"


def _render_pdf(report: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    buf = io.BytesIO()
    branding = report.get("branding") or {}
    brand_name = (branding.get("brand_name") or "").strip()
    brand_color = (branding.get("brand_color") or "").strip() or "#eef2f7"
    brand_footer = (branding.get("brand_footer") or "").strip()
    try:
        accent = colors.HexColor(brand_color)
    except Exception:
        accent = colors.HexColor("#1f6feb")
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"{brand_name + ' ' if brand_name else ''}site report - {report['project']['name']}",
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle(
        "H1x", parent=styles["Heading1"], fontSize=16, spaceAfter=2, textColor=accent
    )
    h2 = ParagraphStyle("H2x", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    small = ParagraphStyle("Smallx", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#555555"))
    body = styles["Normal"]

    table_style = TableStyle(
        [
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
    )

    def money(v) -> str:
        if v is None:
            return "-"
        return f"£{v:,.2f}"

    story = []
    story.append(
        Paragraph(f"{brand_name + ' — ' if brand_name else ''}Weekly site report", h1)
    )
    story.append(Paragraph(f"<b>{report['project']['name']}</b>", body))
    story.append(
        Paragraph(
            f"Period {report['period']['from_date']} to {report['period']['to_date']} "
            f"&nbsp;|&nbsp; Generated {report['generated_at'][:16].replace('T', ' ')} UTC",
            small,
        )
    )

    prog = report["programme"]
    story.append(Paragraph("Programme", h2))
    rows = [
        ["Metric", "Value"],
        ["Tasks imported", str(prog["total_tasks"])],
        ["Completed", str(prog["completed"])],
        ["In progress", str(prog["in_progress"])],
        ["Pending", str(prog["pending"])],
        ["Overall % complete", f"{prog['pct_complete']}%" if prog["pct_complete"] is not None else "-"],
        ["Planned to finish this period", str(prog["planned_in_period"])],
        ["Completed on plan (PPC)", f"{prog['ppc']}%" if prog["ppc"] is not None else "-"],
    ]
    story.append(Table(rows, colWidths=[70 * mm, 40 * mm], style=table_style))

    if prog["open_in_period"]:
        story.append(Paragraph("Open tasks planned for this period", h2))
        open_rows = [["Task", "Status", "Reason not complete"]]
        for t in prog["open_in_period"][:20]:
            open_rows.append(
                [
                    (t["name"] or "")[:70],
                    (t["status"] or "").replace("_", " "),
                    t["blocker_reason"] or "Not recorded",
                ]
            )
        st = TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
        story.append(Table(open_rows, colWidths=[80 * mm, 30 * mm, 45 * mm], style=st))
        if len(prog["open_in_period"]) > 20:
            story.append(
                Paragraph(
                    f"...and {len(prog['open_in_period']) - 20} more open task"
                    f"{'s' if len(prog['open_in_period']) - 20 != 1 else ''}.",
                    small,
                )
            )

    if prog["reasons"]:
        story.append(Paragraph("Reasons for non-completion", h2))
        reason_rows = [["Reason", "Tasks"]] + [
            [r["reason"], str(r["count"])] for r in prog["reasons"]
        ]
        story.append(Table(reason_rows, colWidths=[100 * mm, 25 * mm], style=table_style))

    waste = report["waste"]
    story.append(Paragraph("Waste log (team-recorded)", h2))
    wrows = [
        ["Metric", "Value"],
        ["Entries logged", str(waste["entries"])],
        ["Recorded cost", money(waste["total_cost"])],
        ["Recorded time (hours)", f"{waste['total_time_hours']:,.2f}"],
    ]
    story.append(Table(wrows, colWidths=[70 * mm, 40 * mm], style=table_style))
    if waste["by_type"]:
        trows = [["Waste type", "Entries", "Cost", "Hours"]]
        for b in waste["by_type"]:
            trows.append(
                [
                    b["waste_type"].replace("_", " "),
                    str(b["count"]),
                    money(b["cost"]),
                    f"{b['time_hours']:,.2f}",
                ]
            )
        story.append(Table(trows, colWidths=[60 * mm, 25 * mm, 35 * mm, 30 * mm], style=table_style))

    fuel = report["fuel"]
    if fuel:
        ft = fuel["totals"]
        story.append(Paragraph("Fuel reconciliation", h2))
        frows = [
            ["Metric", "Value"],
            ["Litres delivered", f"{ft['delivered_litres']:,.1f} L"],
            ["Accounted by plant hours", f"{ft['accounted_litres']:,.1f} L"],
            ["Unexplained draw", f"{ft['unaccounted_litres']:,.1f} L"],
            [
                "Unexplained %",
                f"{ft['unaccounted_pct']}%" if ft["unaccounted_pct"] is not None else "-",
            ],
            ["Bowsers flagged", f"{ft['flagged_bowsers']} / {ft['bowsers']}"],
            ["CO2e (delivered diesel)", f"{ft['co2e_tonnes']:,.2f} t"],
        ]
        if ft.get("estimated_cost_gbp") is not None:
            frows.append(
                [
                    f"Indicative fuel cost (at £{fuel['price_per_litre']:.2f}/L)",
                    money(ft["estimated_cost_gbp"]),
                ]
            )
        story.append(Table(frows, colWidths=[70 * mm, 40 * mm], style=table_style))
        if fuel["bowsers"]:
            brows = [["Bowser", "Delivered L", "Accounted L", "Unexplained L", "CO2e kg", "Status"]]
            for b in fuel["bowsers"]:
                brows.append(
                    [
                        b["bowser"],
                        f"{b['delivered_litres']:,.1f}",
                        f"{b['accounted_litres']:,.1f}",
                        f"{b['unaccounted_litres']:,.1f}",
                        f"{b['co2e_kg']:,.0f}",
                        b["status"].replace("_", " "),
                    ]
                )
            story.append(
                Table(
                    brows,
                    colWidths=[40 * mm, 25 * mm, 25 * mm, 27 * mm, 22 * mm, 32 * mm],
                    style=table_style,
                )
            )

    story.append(Spacer(1, 8))
    story.append(Paragraph("Notes", h2))
    for n in report["notes"]:
        story.append(Paragraph(f"&bull; {n}", small))

    if brand_footer:
        story.append(Spacer(1, 8))
        story.append(Paragraph(brand_footer, small))

    if branding.get("brand_logo_url"):
        story.insert(
            0,
            Paragraph(
                f"<link href='{branding['brand_logo_url']}' color='{accent.hexval()}'>"
                f"{branding['brand_logo_url']}</link>",
                small,
            ),
        )

    doc.build(story)
    return buf.getvalue()


def _render_xlsx(report: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="EEF2F7")
    branding = report.get("branding") or {}
    brand_name = (branding.get("brand_name") or "").strip()
    brand_color = (branding.get("brand_color") or "").strip()
    brand_footer = (branding.get("brand_footer") or "").strip()
    styled = brand_color.startswith("#") and len(brand_color) == 7
    bold = Font(bold=True, color="FFFFFF" if styled else "000000")
    if styled:
        header_fill = PatternFill("solid", fgColor=brand_color[1:].upper())

    def style_header(ws, width_map):
        for col, width in width_map.items():
            ws.column_dimensions[col].width = width
        for cell in ws[1]:
            cell.font = bold
            cell.fill = header_fill
        ws.freeze_panes = "A2"

    ws = wb.active
    if ws is None:
        ws = wb.create_sheet("Summary")
    ws.title = "Summary"
    ws.append(["Metric", "Value"])
    if brand_name:
        ws.append(["Report branding", brand_name])
    if brand_footer:
        ws.append(["Footer", brand_footer])
    ws.append(["Project", report["project"]["name"]])
    ws.append(["From", report["period"]["from_date"]])
    ws.append(["To", report["period"]["to_date"]])
    ws.append(["Generated (UTC)", report["generated_at"]])
    prog = report["programme"]
    ws.append([])
    ws.append(["Programme", ""])
    ws.append(["Tasks imported", prog["total_tasks"]])
    ws.append(["Completed", prog["completed"]])
    ws.append(["In progress", prog["in_progress"]])
    ws.append(["Pending", prog["pending"]])
    ws.append(["Overall % complete", prog["pct_complete"]])
    ws.append(["Planned to finish this period", prog["planned_in_period"]])
    ws.append(["Completed on plan (PPC %)", prog["ppc"]])
    waste = report["waste"]
    ws.append([])
    ws.append(["Waste log (team-recorded)", ""])
    ws.append(["Entries logged", waste["entries"]])
    ws.append(["Recorded cost (GBP)", waste["total_cost"]])
    ws.append(["Recorded time (hours)", waste["total_time_hours"]])
    fuel = report["fuel"]
    if fuel:
        ft = fuel["totals"]
        ws.append([])
        ws.append(["Fuel reconciliation", ""])
        ws.append(["Litres delivered", ft["delivered_litres"]])
        ws.append(["Accounted by plant hours", ft["accounted_litres"]])
        ws.append(["Unexplained draw (L)", ft["unaccounted_litres"]])
        ws.append(["Unexplained %", ft["unaccounted_pct"]])
        ws.append(["Bowsers flagged", ft["flagged_bowsers"]])
        ws.append(["Bowsers total", ft["bowsers"]])
        ws.append(["CO2e (kg)", ft["co2e_kg"]])
        ws.append(["CO2e (tonnes)", ft["co2e_tonnes"]])
        if ft.get("estimated_cost_gbp") is not None:
            ws.append(
                [f"Indicative fuel cost at {fuel['price_per_litre']} GBP/L", ft["estimated_cost_gbp"]]
            )
    ws.append([])
    for n in report["notes"]:
        ws.append(["Note", n])
    style_header(ws, {"A": 46, "B": 70})

    ws2 = wb.create_sheet("Open tasks in period")
    ws2.append(["Task", "Status", "End date", "Reason not complete"])
    for t in prog["open_in_period"]:
        ws2.append([t["name"], t["status"], t["end_date"], t["blocker_reason"]])
    style_header(ws2, {"A": 60, "B": 14, "C": 12, "D": 34})

    ws3 = wb.create_sheet("Waste")
    ws3.append(["Waste type", "Entries", "Cost (GBP)", "Hours"])
    for b in waste["by_type"]:
        ws3.append([b["waste_type"], b["count"], b["cost"], b["time_hours"]])
    style_header(ws3, {"A": 24, "B": 10, "C": 14, "D": 10})

    if fuel and fuel["bowsers"]:
        ws4 = wb.create_sheet("Fuel")
        ws4.append(
            [
                "Bowser",
                "Delivered L",
                "Accounted L",
                "Unexplained L",
                "Unexplained %",
                "CO2e kg",
                "Cost GBP",
                "Status",
                "Deliveries",
                "Usage rows",
            ]
        )
        for b in fuel["bowsers"]:
            ws4.append(
                [
                    b["bowser"],
                    b["delivered_litres"],
                    b["accounted_litres"],
                    b["unaccounted_litres"],
                    b["unaccounted_pct"],
                    b["co2e_kg"],
                    b["estimated_cost_gbp"],
                    b["status"],
                    b["deliveries"],
                    b["usage_rows"],
                ]
            )
        style_header(
            ws4,
            {"A": 22, "B": 14, "C": 14, "D": 14, "E": 14, "F": 12, "G": 12, "H": 22, "I": 12, "J": 12},
        )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _report_or_http(db, user, project_id, from_date, to_date, price_per_litre) -> dict:
    try:
        return build_report(
            db,
            user=user,
            project_id=project_id,
            from_date=from_date,
            to_date=to_date,
            price_per_litre=price_per_litre,
        )
    except FuelImportError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("/reports/weekly")
def weekly_report(
    project_id: int = Query(...),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    price_per_litre: Optional[float] = Query(default=None, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """JSON summary of the weekly pack (same content as the PDF/Excel)."""
    return _report_or_http(
        db, current_user, project_id, from_date, to_date, price_per_litre
    )


@router.get("/reports/weekly.pdf")
def weekly_report_pdf(
    project_id: int = Query(...),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    price_per_litre: Optional[float] = Query(default=None, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """One-page PDF report pack, ready to forward to a director."""
    report = _report_or_http(
        db, current_user, project_id, from_date, to_date, price_per_litre
    )
    _fire_report_webhooks(db, current_user, report)
    pdf = _render_pdf(report)
    return StreamingResponse(
        io.BytesIO(pdf),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_filename(report, "pdf")}"'
        },
    )


@router.get("/reports/weekly.xlsx")
def weekly_report_xlsx(
    project_id: int = Query(...),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    price_per_litre: Optional[float] = Query(default=None, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Excel workbook of the weekly pack (Summary, Open tasks, Waste, Fuel)."""
    report = _report_or_http(
        db, current_user, project_id, from_date, to_date, price_per_litre
    )
    _fire_report_webhooks(db, current_user, report)
    xlsx = _render_xlsx(report)
    return StreamingResponse(
        io.BytesIO(xlsx),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{_filename(report, "xlsx")}"'
        },
    )


# --------------------------------------------------------------------------
# Custom report: pick which sections the pack contains, export JSON or CSV.
# --------------------------------------------------------------------------

_CUSTOM_SECTIONS = ("programme", "waste", "fuel")


def _flatten(prefix: str, value, rows: list) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            _flatten(f"{prefix}.{k}" if prefix else str(k), v, rows)
    elif isinstance(value, list):
        rows.append((prefix + ".count", len(value)))
        for i, item in enumerate(value):
            if isinstance(item, (dict, list)):
                _flatten(f"{prefix}[{i}]", item, rows)
            else:
                rows.append((f"{prefix}[{i}]", item))
    else:
        rows.append((prefix, "" if value is None else value))


@router.get("/reports/custom")
def custom_report(
    project_id: int = Query(...),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    price_per_litre: Optional[float] = Query(default=None, ge=0),
    sections: str = Query(default="programme,waste,fuel"),
    format: str = Query(default="json", pattern="^(json|csv)$"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Build a report from the sections you choose; JSON or a flat CSV."""
    wanted = [s.strip().lower() for s in (sections or "").split(",") if s.strip()]
    unknown = [s for s in wanted if s not in _CUSTOM_SECTIONS]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown section(s): {', '.join(unknown)}. Choose from {', '.join(_CUSTOM_SECTIONS)}",
        )
    if not wanted:
        raise HTTPException(status_code=400, detail="Select at least one section")

    report = _report_or_http(
        db, current_user, project_id, from_date, to_date, price_per_litre
    )
    _fire_report_webhooks(db, current_user, report)
    trimmed = {
        "generated_at": report["generated_at"],
        "project": report["project"],
        "branding": report.get("branding"),
        "period": report["period"],
        "sections": wanted,
    }
    for s in wanted:
        trimmed[s] = report.get(s)

    if format == "json":
        return trimmed

    import csv

    rows: list = []
    for s in wanted:
        _flatten(s, report.get(s), rows)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["metric", "value"])
    writer.writerow(["project", report["project"]["name"]])
    writer.writerow(["from_date", report["period"]["from_date"]])
    writer.writerow(["to_date", report["period"]["to_date"]])
    for k, v in rows:
        writer.writerow([k, v])
    filename = f"{_filename(report, 'csv')}"
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

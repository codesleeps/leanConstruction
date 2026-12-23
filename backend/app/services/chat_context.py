"""Build a compact project-data context block for the in-app AI assistant.

The assistant otherwise answers as a generic lean-construction bot with no
knowledge of the signed-in user's data, which makes the landing-page promise
("answers from your project data") false and embarrasses a live demo.
"""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from ..models import Project, Task
from . import fuel_reconciliation


def _hs2_block() -> str:
    try:
        from ..data_ingestion import calculate_hs2_cost_overrun
    except Exception:
        return ""
    try:
        r = calculate_hs2_cost_overrun()
    except Exception:
        return ""
    lines = [
        "HS2 London-Birmingham Phase 1 (public reference data shown on the dashboard):",
        f"- Original budget GBP {r.get('original_budget', 0)/1e9:.1f}bn; current cost estimate "
        f"GBP {r.get('current_cost_low', 0)/1e9:.1f}bn-{r.get('current_cost_high', 0)/1e9:.1f}bn; "
        f"spent to date GBP {r.get('spent_to_date', 0)/1e9:.1f}bn.",
        f"- Overrun vs original: {r.get('overrun_low_pct')}%-{r.get('overrun_high_pct')}%; "
        f"timeline delay {r.get('timeline_delay_years')} years.",
        f"- Modelled identifiable waste: GBP {r.get('total_identifiable_waste', 0)/1e9:.1f}bn "
        f"({r.get('waste_as_pct_of_current')}% of current cost). This is an analytical model, "
        "not an audited NAO figure - say so if asked.",
    ]
    waste = r.get("waste_breakdown") or []
    if waste:
        top = ", ".join(
            f"{w.get('type')} GBP {w.get('total_cost', 0)/1e9:.2f}bn" for w in waste[:6]
        )
        lines.append(f"- Waste categories: {top}.")
    return "\n".join(lines)


def _projects_block(db: Session, user) -> tuple[str, List[Project]]:
    projects = (
        db.query(Project)
        .filter(Project.owner_id == user.id)
        .order_by(Project.created_at.desc())
        .limit(5)
        .all()
    )
    if not projects:
        return "The signed-in user has no projects yet.", []
    lines = ["Signed-in user's projects:"]
    for p in projects:
        tasks = db.query(Task).filter(Task.project_id == p.id).all()
        open_tasks = sum(1 for t in tasks if (t.status or "").lower() not in ("done", "completed"))
        pbudget = float(p.budget) if p.budget is not None else 0.0
        budget = f"GBP {pbudget:,.0f}" if pbudget else "no budget entered"
        lines.append(
            f"- id {p.id}: {p.name} (status {p.status}, budget {budget}, "
            f"{len(tasks)} tasks, {open_tasks} open)."
        )
    return "\n".join(lines), projects


def _fuel_block(db: Session, user, projects: List[Project]) -> str:
    lines: List[str] = []
    for p in projects[:3]:
        try:
            rec = fuel_reconciliation.reconcile(db, user=user, project_id=int(p.id))
        except Exception:
            continue
        tot = rec.get("totals") or rec
        delivered = tot.get("delivered_litres") or tot.get("total_delivered_litres") or 0
        if not delivered:
            continue
        accounted = tot.get("accounted_litres") or tot.get("total_accounted_litres") or 0
        unaccounted = tot.get("unaccounted_litres") or tot.get("total_unaccounted_litres") or 0
        pct = tot.get("unaccounted_pct") if tot.get("unaccounted_pct") is not None else rec.get("unaccounted_pct")
        flagged = [
            b for b in (rec.get("bowsers") or [])
            if (b.get("status") or "").lower() in ("flagged", "over", "over_threshold")
            or b.get("flagged") is True
        ]
        line = (
            f"- Fuel on '{p.name}': {delivered:,.0f} L delivered, {accounted:,.0f} L explained "
            f"by plant hours, {unaccounted:,.0f} L unaccounted"
            + (f" ({pct}%)" if pct is not None else "")
            + "."
        )
        if flagged:
            parts = []
            for b in flagged[:4]:
                parts.append(
                    f"{b.get('bowser')} ({b.get('unaccounted_pct', b.get('pct'))}% unexplained)"
                )
            line += " Flagged bowsers: " + ", ".join(parts) + "."
        lines.append(line)
    if not lines:
        return ""
    return "Fuel reconciliation (delivered diesel vs plant-hours burn model):\n" + "\n".join(lines)


def _app_block() -> str:
    """What the app screens do - so 'what does import accept' is answered from fact."""
    return (
        "App screens (in-app, signed-in):\n"
        "- /dashboard (Project Command Centre): budget vs current cost, spent to date, "
        "modelled waste breakdown by lean waste category, platform health (AI modules), "
        "project task progress.\n"
        "- /dashboard/fuel (Fuel reconciliation): matches litres delivered per bowser against "
        "plant-hours burn; default variance threshold 2%; upload two CSVs - deliveries "
        "(date, bowser, litres, invoice, supplier) and plant usage (date, bowser, plant, hours, "
        "burn_rate_lph); import mode replace or append. Quick-add forms log a single "
        "delivery or plant-hours entry without a CSV; CSV templates downloadable. Shows CO2e "
        "(2.686 kg CO2e per litre diesel) and an indicative fuel cost at the price per litre "
        "the user enters (default 1.40, user-editable assumption, not an invoice figure), "
        "plus a weekly trend.\n"
        "- /dashboard/last-planner (Last Planner PPC): Percentage Plan Complete per Mon-Sun "
        "week from tasks whose end date falls in the week and whose status is completed; "
        "overall PPC, current-week task list, and a blocker reason recorded per incomplete "
        "task (prerequisite work, design late, materials, labour, plant, access, weather, "
        "client change, rework, permits, other).\n"
        "- /dashboard/report (Weekly report pack): period summary of programme completion, "
        "PPC, open tasks with blocker reasons, waste log and fuel reconciliation, downloadable "
        "as PDF or Excel (.xlsx). A waste quick-add form records a DOWNTIME waste entry "
        "(type, description, cost, time). Figures come only from the user's own rows; only "
        "the diesel CO2e factor and any price per litre are assumptions.\n"
        "- /dashboard/import (Programme import): accepts CSV or Excel (.csv, .xlsx, .xlsm), "
        "max 5 MB and 5000 rows; columns name, start, end, progress, status, priority, hours, "
        "notes; optional project name; replace or append existing tasks.\n"
        "- /dashboard/integrations: Procore, Autodesk Construction Cloud (BIM 360/ACC), PlanGrid, "
        "QuickBooks Online, Microsoft Project (need vendor API credentials to connect); "
        "Oracle Primavera P6 (enterprise licence), Sage (partner programme), Bluebeam "
        "(no public API).\n"
    )


def build_context(db: Session, user) -> str:
    """Compact, factual context block; empty string on any failure."""
    try:
        proj_text, projects = _projects_block(db, user)
        parts = []
        hs2 = _hs2_block()
        if hs2:
            parts.append(hs2)
        parts.append(proj_text)
        parts.append(_app_block())
        fuel = _fuel_block(db, user, projects) if projects else ""
        if fuel:
            parts.append(fuel)
        header = (
            "You are embedded in Lean AI Construction. Use the data below when answering "
            "questions about the user's projects. Quote only figures present here; if a "
            "figure is not here, say it is not recorded in the app rather than inventing one. "
            "Distinguish public reference data (HS2) from the user's own uploaded data.\n\n"
        )
        return header + "\n\n".join(parts)
    except Exception as exc:  # never break chat on context failure
        print(f"chat_context error: {exc}")
        return ""

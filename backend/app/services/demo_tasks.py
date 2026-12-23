"""Realistic titles for seeded demo-project tasks.

Demo rows used to be named "Task 171 - HS2 Phase 1 ...", which reads like a
seed artefact the moment a prospect opens the task list. Titles are now drawn
from the activity vocabulary of the project type instead.

Deterministic: the same project name + count always yields the same titles, so
the one-off DB backfill can reproduce exactly what a fresh mint would seed.
"""
from __future__ import annotations

import random

# HS2 Phase 1 route assets and work sites (public programme names).
_HS2_LOCATIONS = [
    "Euston Tunnel Approaches",
    "Old Oak Common",
    "Northolt Tunnel",
    "West Ruislip Portal",
    "Chiltern Tunnels",
    "Colne Valley Viaduct",
    "Delta Junction",
    "Bromford Tunnel",
    "Birmingham Interchange",
    "Birmingham Curzon Street",
    "Washwood Heath Depot",
    "Calvert Infrastructure Maintenance Depot",
    "North Chilterns",
    "Wendover Cutting",
]

_HS2_ACTIVITIES = [
    "Site establishment and welfare",
    "Utility diversions",
    "Ground investigation",
    "Diaphragm walling",
    "Piling — main works",
    "Piling integrity testing",
    "Bulk excavation and haulage",
    "Spoil conveyance system installation",
    "Tunnel segment casting",
    "TBM factory acceptance testing",
    "TBM launch chamber construction",
    "TBM drive — segment lining",
    "Tunnel waterproofing and cross passages",
    "Instrumentation and monitoring",
    "Retaining wall construction",
    "Bridge deck construction",
    "Deck waterproofing",
    "Steel portal frame erection",
    "Precast façade installation",
    "Roof cladding and rainwater goods",
    "Glazing installation",
    "Drainage and attenuation",
    "Formwork and reinforcement",
    "Concrete pour — slab on grade",
    "Precast platform slab installation",
    "Slab track and track slab",
    "Turnout installation",
    "OHLE mast foundations",
    "OHLE wiring and registration",
    "Signalling and ETCS fit-out",
    "Walkway and cable trough",
    "Cable pulling",
    "MEP first fix",
    "Ventilation shaft sinking",
    "Headhouse fit-out",
    "Fire main and hydrant ring",
    "Communications systems installation",
    "Station fit-out",
    "Acoustic barrier installation",
    "Landscaping and reinstatement",
    "Systems integration and commissioning",
    "Snagging and closeout",
    "Setting out and survey",
    "Trial hole excavation",
    "Haul road maintenance",
    "Materials testing and assurance",
]

# Generic building projects: zone x activity.
_ZONES = [
    "Substructure",
    "Ground floor",
    "First floor",
    "Upper floors",
    "Roof",
    "External envelope",
    "External works",
    "M&E services",
    "Internal finishes",
    "Site logistics",
]

_ACTIVITIES = [
    "Site clearance and setup",
    "Setting out",
    "Excavation and foundations",
    "Drainage and below-slab services",
    "Ground-bearing slab pour",
    "Steel frame erection",
    "Roof structure and covering",
    "External wall build-up",
    "Windows and external doors",
    "Internal partitions",
    "MEP first fix",
    "Plasterboard and plaster",
    "MEP second fix",
    "Joinery and doors",
    "Kitchen and sanitaryware",
    "Floor finishes",
    "Decoration",
    "Balustrades and handrails",
    "Lift and stair installation",
    "Fire stopping and compartmentation",
    "Testing and commissioning",
    "Builders clean and snagging",
    "Paving and soft landscaping",
    "Fencing and boundary works",
    "As-built records and O&M manuals",
    "Handover and certification",
    "Temporary power and water",
    "Scaffold and access",
    "Waste segregation and removal",
    "Materials delivery and storage",
    "Quality inspection and sign-off",
    "Progress reporting",
    "Design coordination",
    "Utility connections",
    "Rainwater goods",
    "Insulation and airtightness",
    "Sprinkler and alarm installation",
    "Door ironmongery and signage",
    "Painting and final touch-up",
    "Pre-handover client walkdown",
]


def _combine(prefixes, activities, count, seed):
    """Deterministic unique "Prefix — Activity" titles."""
    combos = [(p, a) for p in prefixes for a in activities]
    random.Random(seed).shuffle(combos)
    out = []
    for i in range(count):
        if i < len(combos):
            p, a = combos[i]
        else:  # more tasks than pairs: start a second pass with a phase tag
            p, a = combos[i % len(combos)]
            a = f"{a} (Phase {i // len(combos) + 1})"
        out.append((f"{p} — {a}", f"{a} at {p}."))
    return out


def _shuffled(activities, count, seed):
    acts = list(activities)
    random.Random(seed).shuffle(acts)
    return [(a, f"{a}.") for a in acts[:count]]


def demo_task_titles(project_name: str, count: int) -> list[tuple[str, str]]:
    """Return `count` (title, description) pairs for a seeded demo project."""
    if project_name.strip().lower().startswith("hs2"):
        return _combine(_HS2_LOCATIONS, _HS2_ACTIVITIES, count, seed="hs2-phase-1")
    if count <= len(_ACTIVITIES):
        # Small programmes read better as plain activity names
        return _shuffled(_ACTIVITIES, count, seed=project_name)
    return _combine(_ZONES, _ACTIVITIES, count, seed=project_name)

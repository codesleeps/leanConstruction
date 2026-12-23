"""One-off: rename seeded demo tasks "Task N - <project>" to realistic titles.

Only touches rows whose description still matches the seed pattern
("Demo task N for <project>"), using N to reproduce the exact sequence the
current seeding code would generate. Safe to re-run (idempotent).
"""
import re
import sys

sys.path.insert(0, "/app")

from app.database import SessionLocal  # noqa: E402
from app.models import Project, Task  # noqa: E402
from app.services.demo_tasks import demo_task_titles  # noqa: E402

SEED_DESC = re.compile(r"^Demo task(?: description)? (\d+) for ")

db = SessionLocal()
projects = db.query(Project).all()
total = 0
for proj in projects:
    rows = (
        db.query(Task)
        .filter(Task.project_id == proj.id)
        .order_by(Task.id)
        .all()
    )
    seeded = [(t, SEED_DESC.match(t.description or "")) for t in rows]
    seeded = [(t, m) for t, m in seeded if m]
    if not seeded:
        continue
    titles = demo_task_titles(proj.name, len(rows))
    for task, m in seeded:
        j = int(m.group(1)) - 1
        if j >= len(titles):
            continue
        task.name, task.description = titles[j]
        total += 1
    db.commit()
    print(f"project {proj.id} ({proj.name}): {len(seeded)} tasks renamed")
db.close()
print(f"total renamed: {total}")

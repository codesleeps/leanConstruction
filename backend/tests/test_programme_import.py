"""Tests for CSV/Excel programme import and project/task listing endpoints."""
import io
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.auth as auth_module
from app.auth import create_access_token, get_password_hash
from app.database import get_db as db_get_db
from app.main import app, get_db
from app.models import Base, Project, Task, User
from app.startup import ensure_schema_columns

# In-memory SQLite shared across connections so no test artefacts hit disk.
engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db():
    """Reset schema and wire the app's DB dependencies to the test database.

    Dependencies are restored afterwards so this module does not leak into
    test_main / test_integrations regardless of collection order.
    """
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    prev_main = app.dependency_overrides.get(get_db)
    prev_db = app.dependency_overrides.get(db_get_db)
    prev_auth = auth_module.SessionLocal

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[db_get_db] = override_get_db
    auth_module.SessionLocal = TestingSessionLocal

    try:
        yield
    finally:
        if prev_main is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_main
        if prev_db is None:
            app.dependency_overrides.pop(db_get_db, None)
        else:
            app.dependency_overrides[db_get_db] = prev_db
        auth_module.SessionLocal = prev_auth


def make_user(email="import@test.local"):
    db = TestingSessionLocal()
    user = User(
        email=email,
        hashed_password=get_password_hash("secret12345"),
        full_name="Import Tester",
        company="Test Co",
        role="manager",
        is_active=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user_id = user.id
    db.close()
    token = create_access_token(
        data={"sub": email}, expires_delta=timedelta(minutes=30)
    )
    return user_id, {"Authorization": f"Bearer {token}"}


def upload_csv(csv_text, headers, project_name=None, mode="replace", filename="plan.csv"):
    data = {}
    if project_name is not None:
        data["project_name"] = project_name
    if mode is not None:
        data["mode"] = mode
    return client.post(
        "/api/v1/import/programme",
        headers=headers,
        files={"file": (filename, csv_text.encode("utf-8"), "text/csv")},
        data=data,
    )


def upload_xlsx(workbook_bytes, headers, project_name=None, mode="replace", filename="plan.xlsx"):
    data = {}
    if project_name is not None:
        data["project_name"] = project_name
    if mode is not None:
        data["mode"] = mode
    return client.post(
        "/api/v1/import/programme",
        headers=headers,
        files={
            "file": (
                filename,
                workbook_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data=data,
    )


def make_xlsx_bytes(rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ------------------------------------------------------------ CSV happy path

def test_csv_happy_path_maps_dates_progress_and_status():
    user_id, headers = make_user()
    csv_text = "\n".join(
        [
            "Task Name,Start Date,End Date,Progress,Status,Priority,Estimated Hours,WBS",
            "Excavation,2026-01-05,2026-01-12,45%,In Progress,High,16,1.1",
            "Foundations,12/01/2026,20/01/2026,0.45,not started,low,24,1.2",
            ",2026-01-05,2026-01-06,10%,pending,medium,4,1.3",
            "Frame - Ground,21-01-2026,05/02/2026,100,complete,medium,80,1.4",
        ]
    )
    resp = upload_csv(csv_text, headers, project_name="Riverside Build")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["project_name"] == "Riverside Build"
    assert body["mode"] == "replace"
    assert body["rows_read"] == 4
    assert body["tasks_created"] == 3
    assert body["tasks_deleted"] == 0
    assert body["skipped"] == [{"row": 4, "reason": "missing task name"}]
    assert body["warnings"] == []

    db = TestingSessionLocal()
    tasks = db.query(Task).order_by(Task.id).all()
    assert [t.name for t in tasks] == ["Excavation", "Foundations", "Frame - Ground"]
    first = tasks[0]
    assert first.start_date == date(2026, 1, 5)
    assert first.end_date == date(2026, 1, 12)
    assert first.progress == 45.0
    assert first.status == "in_progress"
    assert first.priority == "high"
    assert first.estimated_hours == 16.0
    assert first.description == "1.1"

    second = tasks[1]
    assert second.start_date == date(2026, 1, 12)
    assert second.end_date == date(2026, 1, 20)
    assert second.progress == 45.0
    assert second.status == "pending"
    assert second.priority == "low"

    third = tasks[2]
    assert third.start_date == date(2026, 1, 21)
    assert third.end_date == date(2026, 2, 5)
    assert third.progress == 100.0
    assert third.status == "completed"

    project = db.query(Project).filter(Project.id == body["project_id"]).first()
    assert project.owner_id == user_id
    assert project.status == "active"
    assert project.start_date.date() == date(2026, 1, 5)
    assert project.end_date.date() == date(2026, 2, 5)
    db.close()


def test_progress_normalisation_percent_and_fraction():
    _, headers = make_user()
    csv_text = "\n".join(
        [
            "name,progress",
            "A,45%",
            "B,0.45",
            "C,45",
            "D,0",
            "E,1",
        ]
    )
    resp = upload_csv(csv_text, headers, project_name="Progress Test")
    assert resp.status_code == 200, resp.text
    db = TestingSessionLocal()
    by_name = {t.name: t.progress for t in db.query(Task).all()}
    assert by_name == {"A": 45.0, "B": 45.0, "C": 45.0, "D": 0.0, "E": 100.0}
    db.close()


def test_unparseable_values_warn_without_failing():
    _, headers = make_user()
    csv_text = "\n".join(
        [
            "name,start,finish,progress,status,priority",
            "Task A,not-a-date,2026-02-01,abc,weird,urgent",
            "Task B,,,",
        ]
    )
    resp = upload_csv(csv_text, headers, project_name="Warnings Test")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["tasks_created"] == 2
    fields = {(w["row"], w["field"]) for w in body["warnings"]}
    assert (2, "start") in fields
    assert (2, "progress") in fields
    assert (2, "status") in fields
    assert (2, "priority") in fields
    assert (3, "start") in fields
    assert (3, "end") in fields

    db = TestingSessionLocal()
    task = db.query(Task).filter(Task.name == "Task A").first()
    assert task.start_date is None
    assert task.end_date == date(2026, 2, 1)
    assert task.progress is None
    assert task.status == "pending"
    assert task.priority == "medium"
    db.close()


# ---------------------------------------------------------- XLSX happy path

def test_xlsx_happy_path_uses_real_excel_dates():
    _, headers = make_user()
    workbook_bytes = make_xlsx_bytes(
        [
            ["Activity", "Start", "End", "Percent Complete", "Status", "Priority", "Hours"],
            ["Site setup", datetime(2026, 3, 2), datetime(2026, 3, 6), 0.25, "Active", "High", 12],
            ["Piling", datetime(2026, 3, 9), datetime(2026, 3, 20), 75, "Completed", "low", 60],
        ]
    )
    resp = upload_xlsx(workbook_bytes, headers, project_name="Excel Project")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["rows_read"] == 2
    assert body["tasks_created"] == 2
    assert body["skipped"] == []

    db = TestingSessionLocal()
    tasks = db.query(Task).order_by(Task.id).all()
    assert tasks[0].name == "Site setup"
    assert tasks[0].start_date == date(2026, 3, 2)
    assert tasks[0].end_date == date(2026, 3, 6)
    assert tasks[0].progress == 25.0
    assert tasks[0].status == "in_progress"
    assert tasks[1].progress == 75.0
    assert tasks[1].status == "completed"
    assert tasks[1].estimated_hours == 60.0
    db.close()


def test_description_used_as_name_only_when_no_name_column():
    _, headers = make_user()
    csv_text = "\n".join(
        [
            "Description,Start",
            "Pour slab,2026-04-01",
        ]
    )
    resp = upload_csv(csv_text, headers, project_name="Description Name")
    assert resp.status_code == 200, resp.text
    db = TestingSessionLocal()
    task = db.query(Task).first()
    assert task.name == "Pour slab"
    db.close()


# ------------------------------------------------------------- validation

def test_rejects_unsupported_extension():
    _, headers = make_user()
    resp = client.post(
        "/api/v1/import/programme",
        headers=headers,
        files={"file": ("programme.txt", b"name,start\nA,2026-01-01\n", "text/plain")},
    )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]


def test_rejects_more_than_max_rows():
    _, headers = make_user()
    lines = ["name,start"] + [f"Task {i},2026-01-01" for i in range(5001)]
    resp = upload_csv("\n".join(lines), headers, project_name="Too Many Rows")
    assert resp.status_code == 400
    assert "5000" in resp.json()["detail"]


def test_rejects_oversized_file():
    _, headers = make_user()
    big = b"name,start\n" + (b"A,2026-01-01\n" * 450_000)  # > 5 MB
    assert len(big) > 5 * 1024 * 1024
    resp = client.post(
        "/api/v1/import/programme",
        headers=headers,
        files={"file": ("big.csv", big, "text/csv")},
    )
    assert resp.status_code == 413


def test_rejects_missing_name_column():
    _, headers = make_user()
    resp = upload_csv("start,end\n2026-01-01,2026-01-02\n", headers, project_name="No Name")
    assert resp.status_code == 400
    assert "name column" in resp.json()["detail"].lower()


# ------------------------------------------------------------------- auth

def test_auth_required_for_all_endpoints():
    resp = client.post(
        "/api/v1/import/programme",
        files={"file": ("plan.csv", b"name\nA\n", "text/csv")},
    )
    assert resp.status_code == 401
    assert client.get("/api/v1/projects").status_code == 401
    assert client.get("/api/v1/projects/1/tasks").status_code == 401


# -------------------------------------------------------- owner scoping

def test_owner_scoping_projects_and_tasks():
    _, headers_a = make_user("owner-a@test.local")
    _, headers_b = make_user("owner-b@test.local")

    resp = upload_csv("name,start\nA task,2026-01-01\n", headers_a, project_name="Owner A Project")
    assert resp.status_code == 200, resp.text
    project_id = resp.json()["project_id"]

    # Owner sees the project and tasks
    listing = client.get("/api/v1/projects", headers=headers_a)
    assert listing.status_code == 200
    names = [p["name"] for p in listing.json()["projects"]]
    assert "Owner A Project" in names
    assert listing.json()["projects"][0]["task_count"] == 1

    tasks = client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers_a)
    assert tasks.status_code == 200
    assert tasks.json()["tasks"][0]["name"] == "A task"

    # Other user gets 404 on tasks and does not see the project
    other_tasks = client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers_b)
    assert other_tasks.status_code == 404
    other_listing = client.get("/api/v1/projects", headers=headers_b)
    assert other_listing.status_code == 200
    assert other_listing.json()["projects"] == []

    # Same project name imported by user B creates B's own project, A untouched
    resp_b = upload_csv("name,start\nB task,2026-02-01\n", headers_b, project_name="Owner A Project")
    assert resp_b.status_code == 200
    assert resp_b.json()["project_id"] != project_id
    assert resp_b.json()["tasks_deleted"] == 0


# ------------------------------------------------------- replace vs append

def test_replace_and_append_modes():
    _, headers = make_user()
    first = upload_csv("name,start\nA,2026-01-01\nB,2026-01-02\n", headers, project_name="Mode Project")
    assert first.status_code == 200
    project_id = first.json()["project_id"]
    assert first.json()["tasks_created"] == 2

    # append keeps existing tasks
    appended = upload_csv(
        "name,start\nC,2026-01-03\n",
        headers,
        project_name="Mode Project",
        mode="append",
    )
    assert appended.status_code == 200
    assert appended.json()["project_id"] == project_id
    assert appended.json()["tasks_created"] == 1
    assert appended.json()["tasks_deleted"] == 0

    tasks = client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers).json()["tasks"]
    assert sorted(t["name"] for t in tasks) == ["A", "B", "C"]

    # replace deletes existing tasks first
    replaced = upload_csv(
        "name,start\nD,2026-01-04\n",
        headers,
        project_name="Mode Project",
        mode="replace",
    )
    assert replaced.status_code == 200
    assert replaced.json()["tasks_created"] == 1
    assert replaced.json()["tasks_deleted"] == 3

    tasks = client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers).json()["tasks"]
    assert [t["name"] for t in tasks] == ["D"]


def test_task_listing_orders_by_start_date_nulls_last():
    _, headers = make_user()
    csv_text = "\n".join(
        [
            "name,start",
            "No date,",
            "Later,2026-05-01",
            "Earlier,2026-01-01",
        ]
    )
    resp = upload_csv(csv_text, headers, project_name="Ordering Project")
    assert resp.status_code == 200
    project_id = resp.json()["project_id"]
    tasks = client.get(f"/api/v1/projects/{project_id}/tasks", headers=headers).json()["tasks"]
    assert [t["name"] for t in tasks] == ["Earlier", "Later", "No date"]


def test_default_project_name_is_file_stem():
    _, headers = make_user()
    resp = upload_csv(
        "name\nA\n",
        headers,
        project_name=None,
        filename="Bridge Works 2026.csv",
    )
    assert resp.status_code == 200
    assert resp.json()["project_name"] == "Bridge Works 2026"


def test_invalid_mode_rejected():
    _, headers = make_user()
    resp = upload_csv("name\nA\n", headers, project_name="Bad Mode", mode="overwrite")
    assert resp.status_code == 400
    assert "mode" in resp.json()["detail"]


# ------------------------------------------------------ schema migration

def test_ensure_schema_columns_adds_missing_task_columns(tmp_path):
    legacy_engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with legacy_engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY, project_id INTEGER, "
                "name VARCHAR, status VARCHAR, priority VARCHAR)"
            )
        )
    ensure_schema_columns(bind=legacy_engine)
    # idempotent second call must not raise
    ensure_schema_columns(bind=legacy_engine)
    columns = {c["name"] for c in inspect(legacy_engine).get_columns("tasks")}
    assert {"start_date", "end_date", "progress"} <= columns

"""Tests for fuel reconciliation: deliveries CSV, usage CSV, per-bowser reconciliation."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.auth as auth_module
from app.auth import create_access_token, get_password_hash
from app.database import get_db as db_get_db
from app.main import app, get_db
from app.models import Base, Project, User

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


def make_user_project(email="fuel@test.local"):
    db = TestingSessionLocal()
    user = User(
        email=email,
        hashed_password=get_password_hash("secret12345"),
        full_name="Fuel Tester",
        company="Test Co",
        role="manager",
        is_active=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    project = Project(name="A12 Package 1", owner_id=user.id)
    db.add(project)
    db.commit()
    db.refresh(project)
    project_id = project.id
    db.close()
    token = create_access_token(data={"sub": email}, expires_delta=timedelta(minutes=30))
    return project_id, {"Authorization": f"Bearer {token}"}


def upload_deliveries(csv_text, headers, project_id, mode="replace"):
    return client.post(
        "/api/v1/fuel/deliveries",
        headers=headers,
        files={"file": ("deliveries.csv", csv_text.encode("utf-8"), "text/csv")},
        data={"project_id": str(project_id), "mode": mode},
    )


def upload_usage(csv_text, headers, project_id, mode="replace"):
    return client.post(
        "/api/v1/fuel/usage",
        headers=headers,
        files={"file": ("usage.csv", csv_text.encode("utf-8"), "text/csv")},
        data={"project_id": str(project_id), "mode": mode},
    )


DELIVERIES = """date,bowser,litres,invoice,supplier
2026-11-02,BOWSER-1,5000,INV-100,Certas
2026-11-10,BOWSER-1,4500,INV-118,Certas
2026-11-03,BOWSER-2,3000,INV-101,Certas
"""

# Bowser-1: delivered 9500. Accounted: 2 machines x 40h x 8 L/h = 640 + 100 L...
# 300h * 8 = 2400; 200h * 10 = 2000 -> wait, keep it explicit below.
USAGE = """date,bowser,plant,hours,burn rate lph
2026-11-03,BOWSER-1,excavator-01,100,8
2026-11-04,BOWSER-1,dumper-02,200,10
2026-11-05,BOWSER-1,excavator-01,100,8
2026-11-06,BOWSER-2,telehandler-01,300,10
"""


def test_deliveries_and_usage_upload_and_reconcile_happy_path():
    project_id, headers = make_user_project()

    r = upload_deliveries(DELIVERIES, headers, project_id)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["rows_imported"] == 3 and body["rows_read"] == 3
    assert body["skipped"] == []

    r = upload_usage(USAGE, headers, project_id)
    assert r.status_code == 200, r.text
    assert r.json()["rows_imported"] == 4

    r = client.get(
        f"/api/v1/fuel/reconciliation?project_id={project_id}",
        headers=headers,
    )
    assert r.status_code == 200, r.text
    rec = r.json()
    by_bowser = {b["bowser"]: b for b in rec["bowsers"]}

    b1 = by_bowser["BOWSER-1"]
    # delivered 9500; accounted = (100*8)+(200*10)+(100*8) = 800+2000+800 = 3600
    assert b1["delivered_litres"] == 9500.0
    assert b1["accounted_litres"] == 3600.0
    assert b1["unaccounted_litres"] == 5900.0
    assert b1["unaccounted_pct"] == round(5900 / 9500 * 100, 2)
    assert b1["status"] == "variance" and b1["flagged"] is True
    assert b1["deliveries"] == 2 and b1["usage_rows"] == 3
    assert b1["plants"] == ["dumper-02", "excavator-01"]

    b2 = by_bowser["BOWSER-2"]
    # delivered 3000; accounted = 300*10 = 3000 -> ok
    assert b2["delivered_litres"] == 3000.0
    assert b2["accounted_litres"] == 3000.0
    assert b2["unaccounted_litres"] == 0.0
    assert b2["status"] == "ok" and b2["flagged"] is False

    assert rec["totals"]["delivered_litres"] == 12500.0
    assert rec["totals"]["accounted_litres"] == 6600.0
    assert rec["totals"]["unaccounted_litres"] == 5900.0
    assert rec["totals"]["flagged_bowsers"] == 1
    assert rec["totals"]["bowsers"] == 2


def test_bowser_with_no_usage_rows_is_flagged_no_usage_data():
    project_id, headers = make_user_project()
    assert upload_deliveries(DELIVERIES, headers, project_id).status_code == 200
    assert upload_usage(USAGE, headers, project_id).status_code == 200

    csv_text = "date,bowser,litres\n2026-11-05,BOWSER-3,2000\n"
    assert upload_deliveries(csv_text, headers, project_id, mode="append").status_code == 200

    rec = client.get(f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=headers).json()
    b3 = {b["bowser"]: b for b in rec["bowsers"]}["BOWSER-3"]
    assert b3["status"] == "no_usage_data" and b3["flagged"] is True
    assert b3["unaccounted_litres"] == 2000.0


def test_usage_exceeding_deliveries_is_flagged():
    project_id, headers = make_user_project()
    assert upload_deliveries("date,bowser,litres\n2026-11-02,BOWSER-1,1000\n", headers, project_id).status_code == 200
    assert upload_usage(
        "date,bowser,plant,hours,burn_rate_lph\n2026-11-03,BOWSER-1,exc-1,200,10\n",
        headers,
        project_id,
    ).status_code == 200
    rec = client.get(f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=headers).json()
    b = rec["bowsers"][0]
    assert b["accounted_litres"] == 2000.0
    assert b["unaccounted_litres"] == -1000.0
    assert b["status"] == "usage_exceeds_deliveries" and b["flagged"] is True


def test_date_window_and_threshold_filter_the_reconciliation():
    project_id, headers = make_user_project()
    csv_text = (
        "date,bowser,litres\n"
        "2026-11-02,BOWSER-1,1000\n"
        "2026-12-01,BOWSER-1,1000\n"
    )
    assert upload_deliveries(csv_text, headers, project_id).status_code == 200
    usage = (
        "date,bowser,plant,hours,burn_rate_lph\n"
        "2026-11-03,BOWSER-1,exc-1,100,9.8\n"
        "2026-12-02,BOWSER-1,exc-1,100,10\n"
    )
    assert upload_usage(usage, headers, project_id).status_code == 200

    # November only: delivered 1000, accounted 980 -> 2% variance, inside default 2%
    r = client.get(
        f"/api/v1/fuel/reconciliation?project_id={project_id}&from_date=2026-11-01&to_date=2026-11-30",
        headers=headers,
    )
    rec = r.json()
    assert rec["totals"]["delivered_litres"] == 1000.0
    assert rec["totals"]["accounted_litres"] == 980.0
    assert rec["bowsers"][0]["status"] == "ok"

    # Tighten threshold to 1% -> flagged
    r = client.get(
        f"/api/v1/fuel/reconciliation?project_id={project_id}&from_date=2026-11-01&to_date=2026-11-30&threshold_pct=1",
        headers=headers,
    )
    assert r.json()["bowsers"][0]["status"] == "variance"

    # Full range: 2000 delivered, 1980 accounted -> 1% -> ok at 2%
    rec_all = client.get(
        f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=headers
    ).json()
    assert rec_all["totals"]["delivered_litres"] == 2000.0
    assert rec_all["totals"]["accounted_litres"] == 1980.0


def test_bad_rows_are_skipped_with_reasons_and_bad_headers_rejected():
    project_id, headers = make_user_project()
    csv_text = (
        "date,bowser,litres\n"
        "2026-11-02,BOWSER-1,1000\n"
        "not-a-date,BOWSER-1,500\n"
        "2026-11-04,,500\n"
        "2026-11-05,BOWSER-1,abc\n"
        "2026-11-06,BOWSER-1,0\n"
    )
    r = upload_deliveries(csv_text, headers, project_id)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["rows_read"] == 5
    assert body["rows_imported"] == 1
    assert len(body["skipped"]) == 4
    assert all("reason" in s and s["row"] >= 3 for s in body["skipped"])

    r = upload_usage("date,bowser\n2026-11-02,BOWSER-1\n", headers, project_id)
    assert r.status_code == 400
    assert "missing required column" in r.json()["detail"].lower()


def test_replace_vs_append_mode_and_ownership_and_file_type():
    project_id, headers = make_user_project()
    assert upload_deliveries(DELIVERIES, headers, project_id, mode="replace").status_code == 200
    r = upload_deliveries("date,bowser,litres\n2026-11-20,BOWSER-9,100\n", headers, project_id, mode="replace")
    assert r.json()["rows_deleted"] == 3 and r.json()["rows_imported"] == 1
    rec = client.get(f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=headers).json()
    assert [b["bowser"] for b in rec["bowsers"]] == ["BOWSER-9"]

    r = upload_deliveries("date,bowser,litres\n2026-11-21,BOWSER-9,50\n", headers, project_id, mode="append")
    assert r.json()["rows_imported"] == 1
    rec = client.get(f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=headers).json()
    assert rec["totals"]["delivered_litres"] == 150.0

    # Other user's project -> 404
    _, other_headers = make_user_project(email="other@test.local")
    r = upload_deliveries(DELIVERIES, other_headers, project_id)
    assert r.status_code == 404
    assert client.get(f"/api/v1/fuel/reconciliation?project_id={project_id}", headers=other_headers).status_code == 404

    # Wrong file type
    r = client.post(
        "/api/v1/fuel/deliveries",
        headers=headers,
        files={"file": ("deliveries.xlsx", b"xx", "application/octet-stream")},
        data={"project_id": str(project_id)},
    )
    assert r.status_code == 400

"""Startup resilience — runs on every container start to fix common crash-recovery issues."""
import time
import logging

logger = logging.getLogger("startup")

# Columns added to `tasks` after the table already existed in production.
# Base.metadata.create_all() never ALTERs existing tables, so we add them by
# hand (idempotently) on every boot.
TASK_EXTRA_COLUMNS = {
    "start_date": "DATE",
    "end_date": "DATE",
    "progress": "FLOAT",
    "blocker_reason": "VARCHAR(120)",
}

# White-label / branding fields added to `users` after the table existed.
USER_EXTRA_COLUMNS = {
    "brand_name": "VARCHAR(120)",
    "brand_color": "VARCHAR(16)",
    "brand_footer": "VARCHAR(200)",
    "brand_logo_url": "VARCHAR(300)",
}


def ensure_schema_columns(bind=None):
    """Add nullable columns missing from tables that pre-date them.

    Works on both Postgres (prod) and SQLite (tests). Safe to call repeatedly:
    existing columns are detected via SQLAlchemy inspect() and skipped.
    """
    from sqlalchemy import inspect, text
    from .database import engine as default_engine

    target_engine = bind or default_engine
    try:
        inspector = inspect(target_engine)
        tables = set(inspector.get_table_names())
        # uvicorn runs multiple workers, so two processes can race here. Add each
        # column in its own transaction and tolerate "already exists" on Postgres.
        for table, wanted in (
            ("tasks", TASK_EXTRA_COLUMNS),
            ("users", USER_EXTRA_COLUMNS),
        ):
            if table not in tables:
                continue
            try:
                existing = {col["name"] for col in inspector.get_columns(table)}
                missing = [(name, ddl) for name, ddl in wanted.items() if name not in existing]
                for name, ddl in missing:
                    try:
                        with target_engine.begin() as conn:
                            if target_engine.dialect.name == "postgresql":
                                conn.execute(
                                    text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {name} {ddl}")
                                )
                            else:
                                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
                        logger.info("Added missing column %s.%s", table, name)
                    except Exception as exc:
                        logger.info("Column %s.%s not added (may already exist): %s", table, name, exc)
            except Exception as exc:
                logger.warning("Schema column check failed for %s: %s", table, exc)
    except Exception as exc:  # never block startup on a schema nicety
        logger.warning("Schema column check failed: %s", exc)


def ensure_demo_user():
    """Create demo user if missing (survives DB resets)."""
    from .database import SessionLocal
    from .models import User
    from .auth import get_password_hash

    max_retries = 10
    for i in range(max_retries):
        try:
            db = SessionLocal()
            demo = db.query(User).filter(User.email == "demo@leanconstruction.ai").first()
            if not demo:
                demo = User(
                    email="demo@leanconstruction.ai",
                    hashed_password=get_password_hash("demo123"),
                    full_name="Demo User",
                    company="Demo Construction Co",
                    role="Project Manager",
                    company_size="small",
                    construction_type="commercial",
                    is_active=1,
                    email_verified=True,
                )
                db.add(demo)
                db.commit()
                logger.info("Demo user created")
            else:
                logger.info("Demo user exists")
            db.close()
            return
        except Exception as e:
            logger.warning(f"DB not ready (attempt {i+1}/{max_retries}): {e}")
            time.sleep(3)
    logger.error("Failed to ensure demo user after retries")

def run_startup():
    logger.info("Running startup checks...")
    ensure_schema_columns()
    ensure_demo_user()
    logger.info("Startup complete")

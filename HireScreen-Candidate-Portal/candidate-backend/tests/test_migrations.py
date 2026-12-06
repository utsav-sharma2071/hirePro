from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_initial_migration_creates_candidate_schema(tmp_path, monkeypatch):
    database_path = tmp_path / "migration-test.db"
    test_database_url = f"sqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", test_database_url)
    alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))

    command.upgrade(alembic_config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert {
        "accounts",
        "applications",
        "auth_tokens",
        "email_outbox",
        "hr_outbox",
        "jobs",
        "status_sync_state",
        "sync_state",
        "alembic_version",
    }.issubset(tables)

    insp = inspect(create_engine(f"sqlite:///{database_path.as_posix()}"))
    try:
        unique_names = {c["name"] for c in insp.get_unique_constraints("applications")}
        index_names = {i["name"] for i in insp.get_indexes("applications")}
        email_cols = {c["name"] for c in insp.get_columns("email_outbox")}
    finally:
        insp.engine.dispose()
    assert "one_application_per_job" not in unique_names
    assert "ix_applications_account_job" in index_names
    assert "bcc_emails" in email_cols

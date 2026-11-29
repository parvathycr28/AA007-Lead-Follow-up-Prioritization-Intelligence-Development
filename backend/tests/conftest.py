
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.base import Base
import app.db.models  # noqa: F401 - register all database models


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_TEST_DATABASE = "aa007_p01_test"


@pytest.fixture(scope="session")
def p01_test_engine():
    """Create a connection to the isolated P01 PostgreSQL test database."""

    database_url = os.getenv("P01_TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "P01_TEST_DATABASE_URL is not configured."
        )

    parsed_url = make_url(database_url)

    if parsed_url.database != EXPECTED_TEST_DATABASE:
        raise RuntimeError(
            "Refusing to run integration tests against a database "
            "other than aa007_p01_test."
        )

    previous_database_url = os.environ.get("DATABASE_URL")

    try:
        os.environ["DATABASE_URL"] = database_url

        alembic_config = Config(
            str(PROJECT_ROOT / "alembic.ini")
        )
        command.upgrade(alembic_config, "head")

    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    yield engine

    engine.dispose()


def clear_test_records(engine):
    """Clear application records while preserving the migration history."""

    preparer = engine.dialect.identifier_preparer

    table_names = [
        preparer.format_table(table)
        for table in reversed(Base.metadata.sorted_tables)
        if table.name != "alembic_version"
    ]

    if not table_names:
        return

    statement = (
        "TRUNCATE TABLE "
        + ", ".join(table_names)
        + " RESTART IDENTITY CASCADE"
    )

    with engine.begin() as connection:
        connection.execute(text(statement))


@pytest.fixture
def p01_db_session(p01_test_engine):
    """Provide a clean PostgreSQL session for an integration test."""

    clear_test_records(p01_test_engine)

    db = Session(
        bind=p01_test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    try:
        yield db
    finally:
        db.close()
        clear_test_records(p01_test_engine)
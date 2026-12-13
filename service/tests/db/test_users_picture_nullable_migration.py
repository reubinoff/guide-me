from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlmodel import Session

from alembic import command
from service.config import get_config
from service.db.tables.users import UsersTable
from service.models.auth import GoogleUserInfo
from service.utils.init_db import init_tables
from service.utils.test_db_guard import assert_disposable_database

ALEMBIC_INI = Path(__file__).resolve().parents[1].parent / "src" / "alembic" / "alembic.ini"


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.mark.asyncio
async def test_pictureless_user_survives_migrated_schema(async_service_dal) -> None:
    user = await async_service_dal.users_dal.add_user(
        GoogleUserInfo(
            email="no-picture@example.com",
            name="No Picture",
            google_id="gp-none",
            picture=None,
            email_verified=True,
        )
    )
    assert user.picture is None
    again = await async_service_dal.users_dal.get_user_by_email(user.email)
    assert again is not None
    assert again.picture is None


def test_migration_makes_picture_nullable_on_fresh_database() -> None:
    config = get_config().db
    assert_disposable_database(config)
    sync_url = config.build_db_url(async_db=False)
    engine = create_engine(sync_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(_alembic_config(sync_url), "head")
    insp = inspect(engine)
    picture = next(c for c in insp.get_columns("users") if c["name"] == "picture")
    assert picture["nullable"] is True
    with Session(engine) as session:
        session.add(
            UsersTable(
                email="migrated-none@example.com",
                name="Migrated",
                picture=None,
                google_id="migrated-none",
            )
        )
        session.commit()
    init_tables(config)

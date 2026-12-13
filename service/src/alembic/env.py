import alembic_postgresql_enum  # noqa: F401
import logfire
from sqlalchemy import create_engine, pool

from alembic import context
from service.config import get_config
from service.db import SQLModel

config = context.config


target_metadata = SQLModel.metadata


def get_url() -> str:
    db_cfg = get_config().db
    return db_cfg.build_db_url(False)


def run_migrations_offline() -> None:
    logfire.info("run_migrations_offline")
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    logfire.info("run_migrations_online")
    connectable = create_engine(get_url(), poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

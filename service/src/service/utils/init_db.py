import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from functools import lru_cache
from threading import Lock
from typing import Any, TypedDict

import logfire
import orjson
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel, create_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import DBSettings


class _EngineCache(TypedDict, total=False):
    sync_engine: Engine
    async_engine: AsyncEngine


_engine_creation_lock = Lock()
_engines: _EngineCache = {}


def drop_tables(
    config: DBSettings,
    base_table: type[SQLModel] | None = None,
) -> None:
    """Drop database tables."""
    db_engine = get_sync_engine(config)
    if base_table is None:
        base_table = SQLModel
    base_table.metadata.drop_all(bind=db_engine)
    _clear_async_engine_caches()


def clear_engine_caches() -> None:
    """Dispose cached engines so a rejected target cannot reuse a previous connection."""
    with _engine_creation_lock:
        sync_engine = _engines.pop("sync_engine", None)
        if sync_engine is not None:
            sync_engine.dispose()
        async_engine = _engines.pop("async_engine", None)
        if async_engine is not None:
            # DDL/guard paths may run outside the event loop that owns async connections.
            async_engine.sync_engine.dispose(close=False)
        _get_async_db_engine_cached.cache_clear()
        _get_async_session_maker_cached.cache_clear()


def _clear_async_engine_caches() -> None:
    clear_engine_caches()


def init_tables(
    config: DBSettings,
    base_table: type[SQLModel] | None = None,
) -> None:
    """Initialize database tables. Always uses sync engine for DDL operations."""
    logfire.info("Initiating tables (using sync engine for DDL)")
    db_engine = get_sync_engine(config)
    if base_table is None:
        base_table = SQLModel
    base_table.metadata.create_all(bind=db_engine)


def orjson_serializer(obj: Any) -> str:
    return orjson.dumps(obj, option=orjson.OPT_SERIALIZE_NUMPY | orjson.OPT_NAIVE_UTC).decode()


def get_sync_engine(config: DBSettings) -> Engine:
    """Get synchronous database engine (psycopg2)."""
    if "sync_engine" in _engines:
        return _engines["sync_engine"]

    with _engine_creation_lock:
        if "sync_engine" in _engines:
            return _engines["sync_engine"]

        db_url: str = config.build_db_url(async_db=False)
        kwargs = _get_db_conn_args(config, async_db=False)
        pool_size = config.pool_size
        max_overflow = config.max_overflow
        masked_url = db_url.replace(config.password, "******")
        logfire.info(
            f"Creating sync db engine with pool_size={pool_size}, max_overflow={max_overflow}, url={masked_url}"
        )
        engine = create_engine(
            db_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=config.pool_timeout,
            **kwargs,
        )
        _engines["sync_engine"] = engine
    return engine


def get_async_engine(config: DBSettings) -> AsyncEngine:
    """Get asynchronous database engine (asyncpg)."""
    if "async_engine" in _engines:
        return _engines["async_engine"]

    with _engine_creation_lock:
        if "async_engine" in _engines:
            return _engines["async_engine"]

        db_url: str = config.build_db_url(async_db=True)
        kwargs = _get_db_conn_args(config, async_db=True)
        pool_size = config.pool_size
        max_overflow = config.max_overflow
        masked_url = db_url.replace(config.password, "******")
        logfire.info(
            f"Creating async db engine with pool_size={pool_size}, max_overflow={max_overflow}, url={masked_url}"
        )
        engine = create_async_engine(
            db_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=config.pool_timeout,
            **kwargs,
        )
        _engines["async_engine"] = engine
    return engine


def get_db_engine(config: DBSettings) -> Engine | AsyncEngine:
    """Get database engine based on config.async_db setting."""
    if config.async_db:
        return get_async_engine(config)
    return get_sync_engine(config)


def _get_db_conn_args(config: DBSettings, async_db: bool = False) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "echo": config.echo_enabled,
        "echo_pool": config.echo_pool_enabled,
        "connect_args": {},
        "json_serializer": orjson_serializer,
        "json_deserializer": orjson.loads,
    }
    if async_db:
        # asyncpg uses 'ssl' parameter as boolean instead of 'sslmode'
        if config.enforce_ssl_mode:
            kwargs["connect_args"]["ssl"] = True
        # When ssl is not enforced, don't pass ssl parameter (asyncpg defaults to preferring SSL)
    # psycopg2 uses 'sslmode' parameter
    elif config.enforce_ssl_mode:
        kwargs["connect_args"]["sslmode"] = "require"
    else:
        kwargs["connect_args"]["sslmode"] = "allow"
    return kwargs


def _get_async_db_engine(config: DBSettings) -> AsyncEngine:
    with _engine_creation_lock:
        db_url: str = config.build_db_url(True)
        kwargs = _get_db_conn_args(config, async_db=True)
        db_url_print = (db_url.replace(config.password, "******"),)
        logfire.info(f"Creating async db engine with url={db_url_print}, kwargs={kwargs}")
        return create_async_engine(db_url, **kwargs)


@lru_cache(maxsize=1)
def _get_async_db_engine_cached(config: DBSettings, event_id: int) -> AsyncEngine:
    del event_id
    return _get_async_db_engine(config)


@lru_cache(maxsize=1)
def _get_async_session_maker_cached(config: DBSettings, event_id: int) -> async_sessionmaker[AsyncSession]:
    db_engine = _get_async_db_engine_cached(config, event_id)
    return async_sessionmaker(bind=db_engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def _get_async_session_imp(config: DBSettings) -> AsyncGenerator[AsyncSession]:
    if type(config) is not DBSettings:
        config = DBSettings(
            **config.model_dump(include=set(DBSettings.model_fields.keys())),
        )
    session_maker = _get_async_session_maker_cached(config, id(asyncio.get_running_loop()))
    async with session_maker() as session:
        yield session


@asynccontextmanager
async def get_async_session(config: DBSettings) -> AsyncGenerator[AsyncSession]:
    logfire.info("Creating async db engine")
    async with _get_async_session_imp(config) as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

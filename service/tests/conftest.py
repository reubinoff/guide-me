"""
Main pytest configuration file.

This file configures pytest and imports all fixtures and mocks.
Database initialization is handled here as an autouse fixture.
"""

from collections.abc import AsyncGenerator
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import logfire
import pytest
from aioresponses import core as aioresponses_core
from dotenv import load_dotenv

# Load test environment variables. Existing process env can still win for nested
# DB objects, so destructive setup must validate the resolved target below.
TEST_ENV_FILE = Path(__file__).parent / "test.env"
if TEST_ENV_FILE.exists():
    load_dotenv(TEST_ENV_FILE)

from service.config import get_config  # noqa: E402
from service.logic.places.sessions import close_sessions  # noqa: E402
from service.utils.init_db import clear_engine_caches, drop_tables, init_tables  # noqa: E402
from service.utils.test_db_guard import UnsafeTestDatabaseError, assert_disposable_database  # noqa: E402

# Import all fixtures and mocks to make them available to tests
from tests.fixtures import *  # noqa: F403, F401, E402
from tests.mocks import *  # noqa: F403, F401, E402

# Configure logfire for tests
logfire.configure(send_to_logfire=False, service_name="tests")


@pytest.fixture(autouse=True)
async def place_http_sessions(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[None]:
    # aioresponses 0.7.9 omits the stream_writer required by aiohttp 3.14.
    # Only the mock response factory needs it: no request bytes went over the wire.
    response = partial(aiohttp.ClientResponse, stream_writer=SimpleNamespace(output_size=0))
    monkeypatch.setattr(aioresponses_core, "ClientResponse", response)
    yield
    await close_sessions()


@pytest.fixture(scope="function", autouse=True)
def init_test_database():
    """
    Initialize database tables before running each test.

    This fixture runs automatically for every test function.
    It drops and recreates all tables to ensure a clean state.
    """
    config = get_config()
    try:
        assert_disposable_database(config.db)
    except UnsafeTestDatabaseError:
        clear_engine_caches()
        raise
    drop_tables(config.db)
    init_tables(config.db)
    yield

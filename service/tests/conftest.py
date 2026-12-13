"""
Main pytest configuration file.

This file configures pytest and imports all fixtures and mocks.
Database initialization is handled here as an autouse fixture.
"""

from pathlib import Path

import logfire
import pytest
from dotenv import load_dotenv

# Load test environment variables
TEST_ENV_FILE = Path(__file__).parent / "test.env"
if TEST_ENV_FILE.exists():
    load_dotenv(TEST_ENV_FILE)

from service.config import get_config  # noqa: E402
from service.utils.init_db import drop_tables, init_tables  # noqa: E402

# Import all fixtures and mocks to make them available to tests
from tests.fixtures import *  # noqa: F403, F401, E402
from tests.mocks import *  # noqa: F403, F401, E402

# Configure logfire for tests
logfire.configure(send_to_logfire=False, service_name="tests")


@pytest.fixture(scope="function", autouse=True)
def init_test_database():
    """
    Initialize database tables before running each test.

    This fixture runs automatically for every test function.
    It drops and recreates all tables to ensure a clean state.
    """
    config = get_config()
    drop_tables(config.db)
    init_tables(config.db)
    yield

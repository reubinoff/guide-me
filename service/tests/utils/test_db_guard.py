from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from service.config import DBSettings
from service.utils import init_db
from service.utils.test_db_guard import (
    DEFAULT_DISPOSABLE_TARGET,
    UnsafeTestDatabaseError,
    assert_disposable_database,
)


def _settings(**overrides: object) -> DBSettings:
    values: dict[str, object] = {
        "hostname": DEFAULT_DISPOSABLE_TARGET.hostname,
        "password": "guideme",
        "username": DEFAULT_DISPOSABLE_TARGET.username,
        "name": DEFAULT_DISPOSABLE_TARGET.name,
        "port": DEFAULT_DISPOSABLE_TARGET.port,
        "enforce_ssl_mode": False,
    }
    values.update(overrides)
    return DBSettings.model_validate(values)


def test_assert_disposable_database_accepts_documented_target() -> None:
    assert_disposable_database(_settings())


@pytest.mark.parametrize(
    "overrides",
    [
        {"hostname": "review.invalid"},
        {"port": 5432},
        {"name": "guide-me-prod"},
        {"name": "production-test"},
        {"username": "other"},
    ],
)
def test_assert_disposable_database_rejects_unexpected_targets(overrides: dict[str, object]) -> None:
    with pytest.raises(UnsafeTestDatabaseError):
        assert_disposable_database(_settings(**overrides))


def test_fixture_body_refuses_bad_target_before_ddl(monkeypatch: pytest.MonkeyPatch) -> None:
    """Preflight that mirrors the autouse fixture without opening a database."""
    drop = MagicMock()
    init = MagicMock()
    clear = MagicMock()
    monkeypatch.setattr(init_db, "drop_tables", drop)
    monkeypatch.setattr(init_db, "init_tables", init)
    monkeypatch.setattr(init_db, "clear_engine_caches", clear)

    bad = _settings(hostname="review.invalid", name="review_sentinel")

    def run_fixture_body(config: DBSettings) -> None:
        try:
            assert_disposable_database(config)
        except UnsafeTestDatabaseError:
            init_db.clear_engine_caches()
            raise
        init_db.drop_tables(config)
        init_db.init_tables(config)

    with pytest.raises(UnsafeTestDatabaseError):
        run_fixture_body(bad)

    drop.assert_not_called()
    init.assert_not_called()
    clear.assert_called_once_with()

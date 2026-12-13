from __future__ import annotations

from dataclasses import dataclass

from service.config import DBSettings


class UnsafeTestDatabaseError(RuntimeError):
    """Raised when destructive tests target a non-disposable database."""


@dataclass(frozen=True, slots=True)
class DisposableDatabaseTarget:
    hostname: str
    port: int
    name: str
    username: str


# Exact match only. Do not accept names that merely contain "test".
DEFAULT_DISPOSABLE_TARGET = DisposableDatabaseTarget(
    hostname="localhost",
    port=5452,
    name="guide-me-test",
    username="guideme",
)


def assert_disposable_database(
    config: DBSettings,
    *,
    expected: DisposableDatabaseTarget = DEFAULT_DISPOSABLE_TARGET,
) -> None:
    actual = (config.hostname, config.port, config.name, config.username)
    wanted = (expected.hostname, expected.port, expected.name, expected.username)
    if actual != wanted:
        raise UnsafeTestDatabaseError(
            "Refusing destructive test setup for unexpected database "
            f"host={config.hostname!r} port={config.port!r} name={config.name!r} "
            f"username={config.username!r}; expected "
            f"host={expected.hostname!r} port={expected.port!r} name={expected.name!r} "
            f"username={expected.username!r}"
        )

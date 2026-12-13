from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from pydantic_extra_types.language_code import LanguageAlpha2


@dataclass
class _Claim:
    expires_at: float
    failed: bool = False


class SpeechJobCoordinator:
    """Coordinate identical narration jobs without holding a database lock."""

    def __init__(self, ttl_seconds: float = 180.0) -> None:
        self._ttl = ttl_seconds
        self._claims: dict[tuple[int, str], _Claim] = {}
        self._lock = asyncio.Lock()

    async def try_claim(self, place_id: int, language: LanguageAlpha2) -> bool:
        key = (place_id, str(language))
        now = time.monotonic()
        async with self._lock:
            claim = self._claims.get(key)
            if claim is not None and claim.expires_at > now and not claim.failed:
                return False
            self._claims[key] = _Claim(expires_at=now + self._ttl, failed=False)
            return True

    async def mark_failed(self, place_id: int, language: LanguageAlpha2) -> None:
        key = (place_id, str(language))
        async with self._lock:
            claim = self._claims.get(key)
            if claim is not None:
                claim.failed = True
                claim.expires_at = time.monotonic() + 15.0

    async def release(self, place_id: int, language: LanguageAlpha2) -> None:
        key = (place_id, str(language))
        async with self._lock:
            self._claims.pop(key, None)


speech_jobs = SpeechJobCoordinator()

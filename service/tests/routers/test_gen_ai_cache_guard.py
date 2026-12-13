from __future__ import annotations

from types import SimpleNamespace

import pytest

from service.routers.gen_ai import _generate_place_details


@pytest.mark.asyncio
async def test_speech_only_row_does_not_satisfy_details_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class FakeGenAiDal:
        @staticmethod
        async def get_completed_summary_by_place_id(place_id: int, language: object):
            return None

    class FakeDal:
        gen_ai_dal = FakeGenAiDal()

    async def fake_details(*args, **kwargs):
        calls.append("generated")
        yield "hello guide"

    monkeypatch.setattr(
        "service.routers.gen_ai.GenAiAgentGuide.get_place_details",
        fake_details,
    )

    chunks = [
        chunk
        async for chunk in _generate_place_details(
            SimpleNamespace(id=7),
            SimpleNamespace(),
            "en",
            "user@example.com",
            7,
            FakeDal(),  # type: ignore[arg-type]
        )
    ]
    assert chunks == ["hello guide"]
    assert calls == ["generated"]

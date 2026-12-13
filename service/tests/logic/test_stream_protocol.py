from __future__ import annotations

import json

import pytest

from service.logic.genai.stream_protocol import encode_stream_event, frame_text_stream, prefers_framed_stream


def test_prefers_framed_stream() -> None:
    assert prefers_framed_stream("application/x-ndjson")
    assert not prefers_framed_stream("text/plain")


@pytest.mark.asyncio
async def test_frame_text_stream_emits_snapshots_and_complete() -> None:
    async def chunks():
        yield "Hello"
        yield "Hello world"

    payloads = [json.loads(p.decode()) async for p in frame_text_stream(chunks())]
    assert payloads == [
        {"type": "snapshot", "text": "Hello"},
        {"type": "snapshot", "text": "Hello world"},
        {"type": "complete", "text": "Hello world"},
    ]
    assert encode_stream_event("error", error="boom").endswith(b"\n")

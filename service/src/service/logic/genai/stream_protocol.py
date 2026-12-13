from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any, Literal

StreamEventType = Literal["snapshot", "complete", "error"]


def encode_stream_event(event_type: StreamEventType, text: str = "", *, error: str | None = None) -> bytes:
    payload: dict[str, Any] = {"type": event_type, "text": text}
    if error is not None:
        payload["error"] = error
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")


def prefers_framed_stream(accept: str | None) -> bool:
    if not accept:
        return False
    return "application/x-ndjson" in accept.lower()


async def frame_text_stream(chunks: AsyncGenerator[str]) -> AsyncGenerator[bytes]:
    last = ""
    async for chunk in chunks:
        last = chunk
        yield encode_stream_event("snapshot", chunk)
    yield encode_stream_event("complete", last)

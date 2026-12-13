"""Offline baseline workload for Guide Me search/text/audio paths.

Run manually after task 01:
  command uv run --no-sync python -m tests.perf.baseline_workload

Timing stays outside CI pass/fail gates.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time
from collections.abc import Awaitable
from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    name: str
    seconds: float


async def _fake_nearby(delay: float) -> None:
    await asyncio.sleep(delay)


async def _fake_stream(delay: float, chunks: int = 5) -> str:
    parts: list[str] = []
    for i in range(chunks):
        await asyncio.sleep(delay / chunks)
        parts.append(f"chunk-{i}")
    return " ".join(parts)


async def _fake_speech(delay: float) -> bytes:
    await asyncio.sleep(delay)
    return b"ID3fake-mp3"


async def _timed(name: str, coro: Awaitable[object]) -> Sample:
    started = time.perf_counter()
    await coro
    return Sample(name, time.perf_counter() - started)


async def run_batch(concurrency: int, cold: bool) -> list[Sample]:
    nearby_delay = 0.05 if cold else 0.01
    text_delay = 0.08 if cold else 0.02
    speech_delay = 0.12 if cold else 0.03

    async def one(i: int) -> list[Sample]:
        return [
            await _timed(f"nearby-{i}", _fake_nearby(nearby_delay)),
            await _timed(f"text-{i}", _fake_stream(text_delay)),
            await _timed(f"speech-{i}", _fake_speech(speech_delay)),
        ]

    groups = await asyncio.gather(*(one(i) for i in range(concurrency)))
    return [sample for group in groups for sample in group]


def summarize(samples: list[Sample], prefix: str) -> None:
    values = [s.seconds for s in samples if s.name.startswith(prefix)]
    if not values:
        return
    p50 = statistics.median(values)
    p95 = sorted(values)[max(0, int(len(values) * 0.95) - 1)]
    print(f"{prefix}: n={len(values)} p50={p50:.4f}s p95={p95:.4f}s")


async def main(concurrencies: list[int]) -> None:
    for concurrency in concurrencies:
        for cold in (True, False):
            label = "cold" if cold else "warm"
            print(f"=== concurrency={concurrency} {label} ===")
            samples = await run_batch(concurrency, cold)
            summarize(samples, "nearby")
            summarize(samples, "text")
            summarize(samples, "speech")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--concurrency", nargs="+", type=int, default=[1, 10, 25])
    args = parser.parse_args()
    asyncio.run(main(args.concurrency))

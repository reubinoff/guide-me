import asyncio

import aiohttp

_sessions: dict[asyncio.AbstractEventLoop, dict[tuple[str, float], aiohttp.ClientSession]] = {}


def get_session(provider: str, timeout_seconds: float = 30.0) -> aiohttp.ClientSession:
    # A session belongs to its event loop. Keep provider cookies and timeouts separate.
    sessions = _sessions.setdefault(asyncio.get_running_loop(), {})
    key = (provider, timeout_seconds)
    session = sessions.get(key)
    if session is None or session.closed:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout_seconds))
        sessions[key] = session
    return session


async def close_sessions() -> None:
    sessions = _sessions.pop(asyncio.get_running_loop(), {})
    for session in sessions.values():
        await session.close()

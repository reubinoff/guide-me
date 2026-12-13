from service.logic.places.sessions import close_sessions, get_session


async def test_sessions_are_reused_per_provider_and_timeout() -> None:
    first = get_session("google")
    other = get_session("wikimedia")
    short = get_session("google", 5)

    assert get_session("google") is first
    assert other is not first
    assert short is not first
    assert short.timeout.total == 5

    await close_sessions()
    assert first.closed and other.closed and short.closed
    assert get_session("google") is not first


async def test_closed_session_is_replaced() -> None:
    session = get_session("overpass", 15)
    await session.close()
    replacement = get_session("overpass", 15)
    assert not replacement.closed
    assert replacement.timeout.total == 15

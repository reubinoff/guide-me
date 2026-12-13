"""
Test mocks for external services and API responses.

This module contains all mock objects and mock context managers used across tests.
"""

import re
from collections.abc import AsyncGenerator, Generator
from contextlib import asynccontextmanager, contextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aioresponses import aioresponses

from service.logic.genai.models import PlaceDetailsAiResponse


@pytest.fixture
def mock_aiohttp(places_result_data: dict, address_result_data: dict):
    """
    Mock all HTTP requests to Google APIs.

    This fixture mocks:
    - Google Places API searchNearby endpoint
    - Google Maps Geocoding API reverse geocoding endpoint
    - Google Places API place details endpoint
    """
    with aioresponses() as m:
        # Mock the Places API searchNearby endpoint
        m.post(
            "https://places.googleapis.com/v1/places:searchNearby",
            payload=places_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Geocoding API reverse geocoding endpoint
        # Use regex pattern to match URL with any query parameters
        m.get(
            re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
            payload=address_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Places API get place details endpoint
        # Using regex pattern to match any place ID
        m.get(
            re.compile(r"https://places\.googleapis\.com/v1/places/[^/]+$"),
            payload={
                "id": "ChIJ9wQBJOQHbUcRoW8D2tDapRw",
                "displayName": {"text": "Stephansdom"},
                "photos": [],
            },
            status=200,
            repeat=True,
        )

        yield m


@pytest.fixture
def mock_agent_result(sample_ai_response: PlaceDetailsAiResponse) -> MagicMock:
    """Create mock agent result with sample AI response."""
    mock_result = MagicMock()
    mock_result.output = sample_ai_response
    return mock_result


@contextmanager
def mock_genai_agent(mock_agent_result: MagicMock) -> Generator:
    """
    Context manager for mocking the GenAI agent.

    Usage:
        with mock_genai_agent(mock_agent_result):
            result = await guide.get_place_details(place)
    """
    with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
        mock_agent.run = AsyncMock(return_value=mock_agent_result)
        yield mock_agent


class MockStreamResult:
    """Mock for agent.run_stream() async context manager."""

    def __init__(self, output_text: str, finish_reason: str = "stop") -> None:
        self.output_text = output_text
        self.finish_reason = finish_reason
        self.response = MagicMock()
        self.response.finish_reason = self.finish_reason
        self.response.text = self.output_text

    async def stream_output(self, debounce_by: float = 0.01) -> AsyncGenerator[str]:
        yield self.output_text


@contextmanager
def mock_genai_agent_streaming(output_text: str, finish_reason: str = "stop") -> Generator:
    """
    Context manager for mocking the GenAI agent streaming.

    Usage:
        with mock_genai_agent_streaming("Some summary text"):
            response = post_request_streaming(...)
    """
    with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:

        @asynccontextmanager
        async def mock_run_stream(**kwargs):
            yield MockStreamResult(output_text, finish_reason=finish_reason)

        mock_agent.run_stream = mock_run_stream
        yield mock_agent

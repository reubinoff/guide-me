import pytest

from service.logic import GoogleMapsService


@pytest.fixture
def google_maps_service(mock_aiohttp):
    """
    Google Maps Service with mocked HTTP responses.
    
    All HTTP calls to Google APIs are intercepted and mocked at the aiohttp level,
    ensuring maximum code coverage without making real API calls.
    """
    return GoogleMapsService()
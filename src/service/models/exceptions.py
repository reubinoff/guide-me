class GuideMeBaseException(Exception):
    """Base exception for all Guide Me service exceptions."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


class GoogleMapsAPIError(GuideMeBaseException):
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class GeocodingError(GoogleMapsAPIError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class PlacesSearchError(GoogleMapsAPIError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class GenAiServiceError(GuideMeBaseException):
    """Raised when the GenAI service cannot fulfill a request."""

    def __init__(self, message: str):
        super().__init__(message)


class UserNotFoundError(GuideMeBaseException):
    """Raised when a user is not found in the database."""

    def __init__(self, message: str):
        super().__init__(message)

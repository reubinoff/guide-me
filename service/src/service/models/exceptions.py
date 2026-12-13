from fastapi import HTTPException, status


class GuideMeBaseException(HTTPException):
    def __init__(self, message: str, status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR):
        self.message = message
        self.status_code = status_code
        super().__init__(status_code=self.status_code, detail=self.message)


class BaseNotFoundError(GuideMeBaseException):
    def __init__(self, message: str, status_code: int = status.HTTP_404_NOT_FOUND):
        super().__init__(message, status_code)


##########################################################################################
class GoogleMapsAPIError(GuideMeBaseException):
    def __init__(self, message: str):
        super().__init__(message)


class GeocodingError(GuideMeBaseException):
    def __init__(self, message: str):
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class PlacesSearchError(GuideMeBaseException):
    def __init__(self, message: str):
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class GenAiServiceError(GuideMeBaseException):
    def __init__(self, message: str, status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR):
        super().__init__(message, status_code)


class GenAiSpeechServiceError(GuideMeBaseException):
    def __init__(self, message: str, status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR):
        super().__init__(message, status_code)


class UserNotFoundError(BaseNotFoundError):
    def __init__(self, email: str | int):
        self.email = email
        super().__init__(self.msg)

    @property
    def msg(self) -> str:
        return f"User with email {self.email} not found"


class GenAiSpeechNotFoundError(BaseNotFoundError):
    def __init__(self, place_id: int | str):
        self.place_id = place_id
        super().__init__(self.msg)

    @property
    def msg(self) -> str:
        return f"Guide speech for place with Place ID {self.place_id} not found"


class PlaceNotFoundError(BaseNotFoundError):
    def __init__(self, place_id: int | str):
        self.place_id = place_id
        super().__init__(self.msg)

    @property
    def msg(self) -> str:
        return f"Place with Place ID {self.place_id} not found"


class PlaceTranslationNotFoundError(BaseNotFoundError):
    def __init__(self, place_id: int | str, language: str):
        self.place_id = place_id
        self.language = language
        super().__init__(self.msg)

    @property
    def msg(self) -> str:
        return f"No translation found for place {self.place_id} in any available language (requested: {self.language})"


class BaseAuthError(GuideMeBaseException):
    def __init__(self, message: str = "Authentication error"):
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED)


class InvalidTokenError(BaseAuthError):
    def __init__(self, message: str = "Invalid token. Please login again."):
        super().__init__(message)


class NotAuthorizedError(BaseAuthError):
    def __init__(self) -> None:
        super().__init__("Not authorized")

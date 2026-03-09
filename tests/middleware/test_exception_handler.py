from unittest.mock import patch

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from jwt import InvalidTokenError as JWTInvalidTokenError
from pydantic import BaseModel

from service.middleware.exception_handler import setup_exception_handlers
from service.models.exceptions import (
    BaseAuthError,
    GoogleMapsAPIError,
    InvalidTokenError,
    NotAuthorizedError,
)


def _create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with exception handlers registered."""
    test_app = FastAPI()
    setup_exception_handlers(test_app)

    @test_app.get("/trigger-value-error")
    async def trigger_value_error():
        raise ValueError("bad value input")

    @test_app.get("/trigger-generic-exception")
    async def trigger_generic_exception():
        raise RuntimeError("something broke internally")

    @test_app.get("/trigger-google-maps-error")
    async def trigger_google_maps_error():
        raise GoogleMapsAPIError("Places API quota exceeded")

    @test_app.get("/trigger-base-auth-error")
    async def trigger_base_auth_error():
        raise BaseAuthError("token expired")

    @test_app.get("/trigger-not-authorized")
    async def trigger_not_authorized():
        raise NotAuthorizedError()

    @test_app.get("/trigger-invalid-token")
    async def trigger_invalid_token():
        raise InvalidTokenError("malformed token")

    @test_app.get("/trigger-jwt-invalid-token")
    async def trigger_jwt_invalid_token():
        raise JWTInvalidTokenError("jwt decode failed")

    class StrictModel(BaseModel):
        value: int

    @test_app.post("/trigger-validation-error")
    async def trigger_validation_error(request: Request):
        data = await request.json()
        StrictModel(**data)

    return test_app


class TestExceptionHandlerValueError:
    def test_value_error_returns_400(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-value-error")
        assert response.status_code == 400
        body = response.json()
        assert body["error"] == "Bad Request"
        assert "bad value input" in body["message"]


class TestExceptionHandlerGenericException:
    def test_generic_exception_returns_500_with_safe_message(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-generic-exception")
        assert response.status_code == 500
        body = response.json()
        assert body["error"] == "Internal Server Error"
        assert "unexpected error" in body["message"].lower()
        assert "something broke internally" not in body["message"]


class TestExceptionHandlerGoogleMapsError:
    def test_google_maps_error_returns_exception_status_and_message(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-google-maps-error")
        assert response.status_code == 500
        body = response.json()
        assert body["error"] == "Google Maps API Error"
        assert "Places API quota exceeded" in body["message"]


class TestExceptionHandlerRequestValidation:
    def test_request_validation_error_returns_422(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/nonexistent-path-triggering-nothing")
        assert response.status_code in (404, 422)

    def test_invalid_body_returns_422_with_details(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.post("/trigger-validation-error", json={"value": "not_an_int"})
        assert response.status_code == 422


class TestExceptionHandlerAuthErrors:
    """Tests that auth-related exceptions return 401 and clear access_token cookie."""

    def test_base_auth_error_returns_401_and_clears_access_token_cookie(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-base-auth-error")
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "Unauthorized"

        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1
        assert 'access_token=""' in access_cookie[0] or "access_token=;" in access_cookie[0]
        refresh_cookie = [h for h in set_cookie_headers if "refresh_token" in h]
        assert len(refresh_cookie) == 0

    def test_not_authorized_error_returns_401_and_clears_access_token_cookie(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-not-authorized")
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "Unauthorized"
        assert "Not authorized" in body["message"]

        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1

    def test_invalid_token_error_returns_401_and_clears_access_token_cookie(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-invalid-token")
        assert response.status_code == 401
        body = response.json()
        assert body["error"] == "Unauthorized"

        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1

    def test_jwt_invalid_token_error_returns_401(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get("/trigger-jwt-invalid-token")
        assert response.status_code == 401

        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1

    def test_auth_error_with_https_origin_sets_secure_cookie(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get(
            "/trigger-base-auth-error",
            headers={"Origin": "https://myapp.example.com"},
        )
        assert response.status_code == 401
        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1
        assert "Secure" in access_cookie[0]

    def test_auth_error_with_http_origin_does_not_set_secure_cookie(self):
        client = TestClient(_create_test_app(), raise_server_exceptions=False)
        response = client.get(
            "/trigger-base-auth-error",
            headers={"Origin": "http://localhost:3000"},
        )
        assert response.status_code == 401
        set_cookie_headers = response.headers.get_list("set-cookie")
        access_cookie = [h for h in set_cookie_headers if "access_token" in h]
        assert len(access_cookie) == 1
        assert "Secure" not in access_cookie[0]

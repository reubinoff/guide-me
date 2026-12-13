from fastapi.testclient import TestClient

from service.main import app


class TestHealthEndpoint:
    def test_health_returns_200_with_status_fields(self) -> None:
        with TestClient(app) as client:
            response = client.get("/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert "current_time" in body
        assert "version" in body

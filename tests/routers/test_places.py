import httpx
from fastapi.testclient import TestClient

from service.config import get_config
from service.db import PlacesHistoryTable, ServiceDAL
from service.logic.auth import create_jwt_token
from service.main import app


async def get_test_client(user_id: int, async_service_dal: ServiceDAL) -> TestClient:
    user = await async_service_dal.users_dal.get_user_by_id(user_id)
    if user is None:
        raise ValueError(f"User with id {user_id} not found")
    valid_token = create_jwt_token(user, get_config().jwt)
    return TestClient(app, headers={"Authorization": f"Bearer {valid_token}"})


def request(path: str, test_client: TestClient) -> httpx.Response:
    response: httpx.Response = test_client.get(path)
    assert response.status_code == 200
    return response.json()


class TestPlacesRouter:
    async def test_get_places(self, user_history: list[PlacesHistoryTable], async_service_dal: ServiceDAL):
        user = user_history[0].user_id
        history_for_test_user = [ph for ph in user_history if ph.user_id == user]
        test_client = await get_test_client(user, async_service_dal)

        history = request("/places", test_client)
        assert len(history) == len(history_for_test_user)
        for item in history:
            assert item["place_id"] in [ph.place_id for ph in history_for_test_user]

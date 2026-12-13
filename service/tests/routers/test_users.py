from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL, UsersTable
from tests.helpers import get_request, get_test_client


class TestGetUserInfo:
    async def test_returns_user_info(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)
        response = get_request("/users/get-user-info", test_client)

        assert response["email"] == test_user.email
        assert response["name"] == test_user.name
        assert response["google_id"] == test_user.google_id

    async def test_returns_404_when_user_not_found(
        self,
        async_service_dal: ServiceDAL,
    ):
        ghost_user = UsersTable(
            id=99999,
            email="ghost@example.com",
            name="Ghost",
            google_id="ghost_id",
        )
        test_client = await get_test_client(ghost_user)
        response = test_client.get("/users/get-user-info")
        assert response.status_code == 404


class TestUpdatePreferredLanguage:
    async def test_updates_language_and_returns_updated_user(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        language_he: LanguageAlpha2,
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        response = test_client.put(
            "/users/update-preferred-language",
            json="he",
        )
        assert response.status_code == 200
        body = response.json()
        assert body["preferred_language"] == "he"
        assert body["email"] == test_user.email

    async def test_rejects_invalid_language(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        response = test_client.put(
            "/users/update-preferred-language",
            json="xyz",
        )
        assert response.status_code == 422

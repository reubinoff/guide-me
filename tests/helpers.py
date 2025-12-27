"""
Test helper functions and utilities.

This module contains reusable helper functions for tests,
such as creating test clients, making requests, etc.
"""

import httpx
from fastapi.testclient import TestClient

from service.config import get_config
from service.db import ServiceDAL, UsersTable
from service.logic.auth import create_jwt_token
from service.main import app


async def get_test_client(user: UsersTable) -> TestClient:
    valid_token = create_jwt_token(user, get_config().jwt, user_id=user.id)
    return TestClient(app, headers={"Authorization": f"Bearer {valid_token}"})


async def get_test_client_by_id(user_id: int, async_service_dal: ServiceDAL) -> TestClient:
    user = await async_service_dal.users_dal.get_user_by_id(user_id)
    if user is None:
        raise ValueError(f"User with id {user_id} not found")
    return await get_test_client(user)


def get_request(path: str, test_client: TestClient, expected_status: int = 200) -> dict:
    response: httpx.Response = test_client.get(path)
    assert response.status_code == expected_status
    return response.json()


def post_request(path: str, test_client: TestClient, payload: dict | None = None, expected_status: int = 200) -> dict:
    response: httpx.Response = test_client.post(path, json=payload)
    assert response.status_code == expected_status
    return response.json()


def post_request_streaming(
    path: str, test_client: TestClient, payload: dict | None = None, expected_status: int = 200
) -> str:
    response: httpx.Response = test_client.post(path, json=payload)
    assert response.status_code == expected_status
    return response.text

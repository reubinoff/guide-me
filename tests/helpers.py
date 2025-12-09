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
    """
    Create a test client with valid JWT token for the given user.

    Args:
        user: User object to create token for

    Returns:
        TestClient configured with Authorization header
    """
    valid_token = create_jwt_token(user, get_config().jwt, user_id=user.id)
    return TestClient(app, headers={"Authorization": f"Bearer {valid_token}"})


async def get_test_client_by_id(user_id: int, async_service_dal: ServiceDAL) -> TestClient:
    """
    Create a test client with valid JWT token for user by ID.

    Args:
        user_id: ID of user to create token for
        async_service_dal: Service DAL to fetch user from database

    Returns:
        TestClient configured with Authorization header

    Raises:
        ValueError: If user with given ID not found
    """
    user = await async_service_dal.users_dal.get_user_by_id(user_id)
    if user is None:
        raise ValueError(f"User with id {user_id} not found")
    return await get_test_client(user)


def get_request(path: str, test_client: TestClient, expected_status: int = 200) -> dict:
    """
    Make a GET request and verify the response status.

    Args:
        path: URL path to request
        test_client: FastAPI test client
        expected_status: Expected HTTP status code (default: 200)

    Returns:
        Response JSON data

    Raises:
        AssertionError: If response status doesn't match expected
    """
    response: httpx.Response = test_client.get(path)
    assert response.status_code == expected_status
    return response.json()


def post_request(path: str, test_client: TestClient, payload: dict, expected_status: int = 200) -> dict:
    """
    Make a POST request and verify the response status.

    Args:
        path: URL path to request
        test_client: FastAPI test client
        payload: JSON payload to send
        expected_status: Expected HTTP status code (default: 200)

    Returns:
        Response JSON data

    Raises:
        AssertionError: If response status doesn't match expected
    """
    response: httpx.Response = test_client.post(path, json=payload)
    assert response.status_code == expected_status
    return response.json()

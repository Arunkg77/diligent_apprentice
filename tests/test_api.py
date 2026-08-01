"""Integration tests for global API configurations.

Verifies system health status, request logging middleware, and global exception handling behaviors.
"""

import os
import tempfile
import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app
from src.routes import get_expense_service
from src.services import ExpenseService
from src.storage import JSONExpenseRepository
from src.utils import (
    DatabaseCorruptionException,
    STATUS_INTERNAL_SERVER_ERROR,
    STATUS_OK,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def temp_expense_file():
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("[]")
    
    yield path
    
    try:
        os.remove(path)
        lock_path = path + ".lock"
        if os.path.exists(lock_path):
            os.remove(lock_path)
    except Exception:
        pass


@pytest.fixture
async def client(temp_expense_file):
    test_repo = JSONExpenseRepository(file_path=temp_expense_file)
    test_service = ExpenseService(test_repo)
    app.dependency_overrides[get_expense_service] = lambda: test_service
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_health_endpoint(client):
    """Test that the GET /health endpoint returns the healthy status."""
    response = await client.get("/health")
    assert response.status_code == STATUS_OK
    assert response.json() == {"status": "healthy"}


@pytest.mark.anyio
async def test_database_corruption_exception_handler(client, temp_expense_file):
    """Test that a DatabaseCorruptionException triggers the 500 global handler."""
    # Define a mock method that raises DatabaseCorruptionException
    async def mock_raise_corruption(*args, **kwargs):
        raise DatabaseCorruptionException("Simulated corruption")

    # Access the service and override the method
    service = app.dependency_overrides[get_expense_service]()
    original_get_expenses = service.get_expenses
    service.get_expenses = mock_raise_corruption
    
    try:
        response = await client.get("/expenses")
        assert response.status_code == STATUS_INTERNAL_SERVER_ERROR
        assert response.json() == {"detail": "Simulated corruption"}
    finally:
        # Restore original
        service.get_expenses = original_get_expenses


@pytest.mark.anyio
async def test_cors_headers(client):
    """Test that appropriate CORS headers are present in responses."""
    # OPTIONS request to test CORS preflight response
    response = await client.options(
        "/expenses",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == STATUS_OK
    assert response.headers.get("access-control-allow-origin") == "*"
    assert "POST" in response.headers.get("access-control-allow-methods", "")

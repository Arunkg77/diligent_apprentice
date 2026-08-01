"""Integration tests for the 'DELETE /expenses/{id}' endpoint.

Verifies successful removal of entries, and appropriate status returns for non-existent and malformed IDs.
"""

import os
import tempfile
import uuid
import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app
from src.routes import get_expense_service
from src.services import ExpenseService
from src.storage import JSONExpenseRepository
from src.utils import STATUS_CREATED, STATUS_NO_CONTENT, STATUS_NOT_FOUND, STATUS_UNPROCESSABLE_ENTITY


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
async def test_delete_expense_success(client):
    """Test that an existing expense can be deleted successfully (returns 204)."""
    # 1. Create an expense
    payload = {
        "title": "Train Ticket",
        "amount": 55.00,
        "category": "Travel",
        "date": "2026-08-01"
    }
    create_res = await client.post("/expenses", json=payload)
    assert create_res.status_code == STATUS_CREATED
    expense_id = create_res.json()["id"]
    
    # 2. Delete the expense
    delete_res = await client.delete(f"/expenses/{expense_id}")
    assert delete_res.status_code == STATUS_NO_CONTENT
    assert not delete_res.content  # 204 should have no content body
    
    # 3. Verify it is gone
    get_res = await client.get("/expenses")
    assert not any(item["id"] == expense_id for item in get_res.json())


@pytest.mark.anyio
async def test_delete_expense_not_found(client):
    """Test that deleting a non-existent UUID returns 404."""
    random_uuid = str(uuid.uuid4())
    response = await client.delete(f"/expenses/{random_uuid}")
    assert response.status_code == STATUS_NOT_FOUND
    assert response.json()["detail"] == f"Expense with ID '{random_uuid}' not found."


@pytest.mark.anyio
async def test_delete_expense_invalid_id(client):
    """Test that deleting with an invalid UUID format returns 422."""
    response = await client.delete("/expenses/invalid-uuid-format")
    assert response.status_code == STATUS_UNPROCESSABLE_ENTITY

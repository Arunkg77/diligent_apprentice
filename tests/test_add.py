"""Integration tests for the 'POST /expenses' endpoint.

Verifies creation success and validation constraints on fields like title, amount, and date.
"""

import os
import tempfile
import pytest
from httpx import AsyncClient, ASGITransport
from decimal import Decimal

from src.main import app
from src.routes import get_expense_service
from src.services import ExpenseService
from src.storage import JSONExpenseRepository
from src.utils import STATUS_CREATED, STATUS_UNPROCESSABLE_ENTITY


@pytest.fixture
def anyio_backend():
    """Specify asyncio as the test runner backend for anyio."""
    return "asyncio"


@pytest.fixture
def temp_expense_file():
    """Fixture to create and clean up a temporary expenses file for isolation."""
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("[]")
    
    yield path
    
    # Cleanup
    try:
        os.remove(path)
        lock_path = path + ".lock"
        if os.path.exists(lock_path):
            os.remove(lock_path)
    except Exception:
        pass


@pytest.fixture
async def client(temp_expense_file):
    """Fixture to build an HTTPX AsyncClient with overridden repository dependency."""
    test_repo = JSONExpenseRepository(file_path=temp_expense_file)
    test_service = ExpenseService(test_repo)
    
    # Override routes provider
    app.dependency_overrides[get_expense_service] = lambda: test_service
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
        
    app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_add_expense_success(client):
    """Test creating an expense with valid parameters succeeds."""
    payload = {
        "title": "Lunch",
        "amount": 42.50,
        "category": "Food",
        "date": "2026-07-31"
    }
    
    response = await client.post("/expenses", json=payload)
    assert response.status_code == STATUS_CREATED
    
    data = response.json()
    assert "id" in data
    assert data["title"] == "Lunch"
    # Decimal representation could serialize to float/string representation in response
    assert float(data["amount"]) == 42.50
    assert data["category"] == "Food"
    assert data["date"] == "2026-07-31"


@pytest.mark.anyio
async def test_add_expense_invalid_title(client):
    """Test that creating an expense with an empty title fails with 422."""
    payloads = [
        {"title": "", "amount": 10.00, "category": "Food", "date": "2026-07-31"},
        {"title": "   ", "amount": 10.00, "category": "Food", "date": "2026-07-31"},
    ]
    
    for payload in payloads:
        response = await client.post("/expenses", json=payload)
        assert response.status_code == STATUS_UNPROCESSABLE_ENTITY


@pytest.mark.anyio
async def test_add_expense_invalid_amount(client):
    """Test that creating an expense with zero or negative amount fails with 422."""
    payloads = [
        {"title": "Lunch", "amount": 0, "category": "Food", "date": "2026-07-31"},
        {"title": "Lunch", "amount": -5.00, "category": "Food", "date": "2026-07-31"},
    ]
    
    for payload in payloads:
        response = await client.post("/expenses", json=payload)
        assert response.status_code == STATUS_UNPROCESSABLE_ENTITY


@pytest.mark.anyio
async def test_add_expense_invalid_category(client):
    """Test that creating an expense with an empty category fails with 422."""
    payload = {
        "title": "Lunch",
        "amount": 12.00,
        "category": "",
        "date": "2026-07-31"
    }
    response = await client.post("/expenses", json=payload)
    assert response.status_code == STATUS_UNPROCESSABLE_ENTITY


@pytest.mark.anyio
async def test_add_expense_invalid_date_format(client):
    """Test that creating an expense with wrong date format fails with 422."""
    payloads = [
        {"title": "Lunch", "amount": 12.00, "category": "Food", "date": "31-07-2026"},
        {"title": "Lunch", "amount": 12.00, "category": "Food", "date": "2026/07/31"},
        {"title": "Lunch", "amount": 12.00, "category": "Food", "date": "invalid-date"},
    ]
    
    for payload in payloads:
        response = await client.post("/expenses", json=payload)
        assert response.status_code == STATUS_UNPROCESSABLE_ENTITY

"""Integration tests for the 'GET /expenses/summary' endpoint.

Verifies aggregation calculations and Decimal correctness for total sums and category breakdowns.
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
from src.utils import STATUS_OK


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
async def test_summary_empty(client):
    """Test summary endpoint on empty storage returns total zero and no categories."""
    response = await client.get("/expenses/summary")
    assert response.status_code == STATUS_OK
    data = response.json()
    assert float(data["total"]) == 0.00
    assert data["categories"] == {}


@pytest.mark.anyio
async def test_summary_single_item(client):
    """Test summary endpoint calculation with a single expense."""
    await client.post("/expenses", json={"title": "Coffee", "amount": 4.50, "category": "Food", "date": "2026-08-01"})
    
    response = await client.get("/expenses/summary")
    assert response.status_code == STATUS_OK
    data = response.json()
    assert float(data["total"]) == 4.50
    assert float(data["categories"]["Food"]) == 4.50


@pytest.mark.anyio
async def test_summary_multiple_categories(client):
    """Test summary calculations across multiple expenses and categories with decimal precision."""
    # Seed multiple items
    expenses = [
        {"title": "Groceries", "amount": 150.75, "category": "Food", "date": "2026-08-01"},
        {"title": "Lunch", "amount": 25.50, "category": "Food", "date": "2026-08-01"},
        {"title": "Uber", "amount": 35.20, "category": "Travel", "date": "2026-08-01"},
        {"title": "Shirt", "amount": 49.99, "category": "Shopping", "date": "2026-08-01"},
    ]
    
    for exp in expenses:
        await client.post("/expenses", json=exp)
        
    response = await client.get("/expenses/summary")
    assert response.status_code == STATUS_OK
    data = response.json()
    
    # Expected:
    # Total = 150.75 + 25.50 + 35.20 + 49.99 = 261.44
    # Food = 150.75 + 25.50 = 176.25
    # Travel = 35.20
    # Shopping = 49.99
    
    assert float(data["total"]) == 261.44
    assert float(data["categories"]["Food"]) == 176.25
    assert float(data["categories"]["Travel"]) == 35.20
    assert float(data["categories"]["Shopping"]) == 49.99

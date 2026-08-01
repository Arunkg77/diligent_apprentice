"""Integration tests for the 'GET /expenses' endpoint filtering.

Verifies filtering by category and ensures listing works properly on empty or populated storage.
"""

import os
import tempfile
import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app
from src.routes import get_expense_service
from src.services import ExpenseService
from src.storage import JSONExpenseRepository
from src.utils import STATUS_CREATED, STATUS_OK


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
async def test_get_expenses_empty(client):
    """Test getting expenses from an empty database returns an empty list."""
    response = await client.get("/expenses")
    assert response.status_code == STATUS_OK
    assert response.json() == []


@pytest.mark.anyio
async def test_get_expenses_all(client):
    """Test retrieving all expenses without filters."""
    # Add two expenses
    await client.post("/expenses", json={"title": "Coffee", "amount": 4.50, "category": "Food", "date": "2026-08-01"})
    await client.post("/expenses", json={"title": "Uber", "amount": 18.00, "category": "Travel", "date": "2026-08-01"})
    
    response = await client.get("/expenses")
    assert response.status_code == STATUS_OK
    data = response.json()
    assert len(data) == 2


@pytest.mark.anyio
async def test_filter_by_category_success(client):
    """Test filtering by category returns only matched items."""
    # Seed expenses
    await client.post("/expenses", json={"title": "Coffee", "amount": 4.50, "category": "Food", "date": "2026-08-01"})
    await client.post("/expenses", json={"title": "Burger", "amount": 12.00, "category": "Food", "date": "2026-08-01"})
    await client.post("/expenses", json={"title": "Taxi", "amount": 25.00, "category": "Travel", "date": "2026-08-01"})
    
    # Filter for 'Food'
    response_food = await client.get("/expenses?category=Food")
    assert response_food.status_code == STATUS_OK
    food_data = response_food.json()
    assert len(food_data) == 2
    assert all(item["category"] == "Food" for item in food_data)
    
    # Filter for 'Travel'
    response_travel = await client.get("/expenses?category=Travel")
    assert response_travel.status_code == STATUS_OK
    travel_data = response_travel.json()
    assert len(travel_data) == 1
    assert travel_data[0]["category"] == "Travel"


@pytest.mark.anyio
async def test_filter_by_category_no_matches(client):
    """Test filtering by a category that does not exist returns an empty list."""
    await client.post("/expenses", json={"title": "Coffee", "amount": 4.50, "category": "Food", "date": "2026-08-01"})
    
    response = await client.get("/expenses?category=Shopping")
    assert response.status_code == STATUS_OK
    assert response.json() == []

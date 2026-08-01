"""Routes module containing FastAPI endpoints.

This module maps HTTP paths to operations in the service layer using APIRouter.
It configures rich OpenAPI metadata (summaries, descriptions, responses) for Swagger.
"""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Path, Query, Response

from src.schemas import (
    ExpenseCreate,
    ExpenseResponse,
    ExpenseSummaryResponse,
    HealthResponse,
)
from src.services import ExpenseService
from src.storage import JSONExpenseRepository
from src.utils import (
    STATUS_CREATED,
    STATUS_NO_CONTENT,
    STATUS_OK,
)

# Instantiate the singleton repository to share across endpoints.
# This points to the default path 'src/expenses.json'.
_repo = JSONExpenseRepository()


def get_expense_service() -> ExpenseService:
    """Dependency injection provider for ExpenseService.

    Returns:
        ExpenseService: An instantiated expense service layer.
    """
    return ExpenseService(_repo)


# Create router instances
router = APIRouter()


@router.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=STATUS_CREATED,
    summary="Add a new expense",
    description=(
        "Validate and record a new expense. Generates a unique UUIDv4 identifier, "
        "stores the expense in expenses.json under atomic concurrency locks, and "
        "returns the persisted expense object."
    ),
    tags=["Expenses"],
)
async def create_expense(
    payload: ExpenseCreate,
    service: ExpenseService = Depends(get_expense_service),
) -> ExpenseResponse:
    """Create a new expense transaction."""
    expense = await service.create_expense(
        title=payload.title,
        amount=payload.amount,
        category=payload.category,
        date_incurred=payload.date,
    )
    return ExpenseResponse.model_validate(expense)


@router.get(
    "/expenses",
    response_model=List[ExpenseResponse],
    status_code=STATUS_OK,
    summary="Get expenses",
    description=(
        "Retrieve all stored expenses. Optional 'category' query parameter "
        "enables filtering expenses by exact category match."
    ),
    tags=["Expenses"],
)
async def get_expenses(
    category: Optional[str] = Query(
        None,
        description="Filter expenses by category name (e.g. 'Food')",
        min_length=1,
    ),
    service: ExpenseService = Depends(get_expense_service),
) -> List[ExpenseResponse]:
    """Retrieve expense transactions, optionally filtered by category."""
    expenses = await service.get_expenses(category=category)
    return [ExpenseResponse.model_validate(e) for e in expenses]


@router.get(
    "/expenses/summary",
    response_model=ExpenseSummaryResponse,
    status_code=STATUS_OK,
    summary="Get expenses summary",
    description=(
        "Calculate and return the cumulative total of all recorded expenses, "
        "along with a breakdown of total expenditure by category."
    ),
    tags=["Expenses"],
)
async def get_summary(
    service: ExpenseService = Depends(get_expense_service),
) -> ExpenseSummaryResponse:
    """Compute aggregate statistics of all expenses."""
    summary_data = await service.get_summary()
    return ExpenseSummaryResponse(
        total=summary_data["total"],
        categories=summary_data["categories"],
    )


@router.delete(
    "/expenses/{id}",
    status_code=STATUS_NO_CONTENT,
    summary="Delete an expense",
    description=(
        "Delete an expense from storage using its UUID. Returns a 204 No Content "
        "on success, or a 404 Not Found if the ID does not exist."
    ),
    tags=["Expenses"],
)
async def delete_expense(
    expense_id: UUID = Path(
        ...,
        alias="id",
        description="The unique UUID of the expense to delete",
    ),
    service: ExpenseService = Depends(get_expense_service),
) -> Response:
    """Remove an expense from storage."""
    await service.delete_expense(expense_id)
    return Response(status_code=STATUS_NO_CONTENT)


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=STATUS_OK,
    summary="Health check",
    description="Check the system status to verify that the service is running normally.",
    tags=["Health"],
)
async def health_check() -> HealthResponse:
    """Check service health status."""
    return HealthResponse(status="healthy")

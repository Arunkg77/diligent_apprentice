"""Services module containing business logic layer for expenses.

This layer orchestrates domain models and the persistence repository.
"""

from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.models import Expense
from src.storage import IExpenseRepository
from src.utils import ExpenseNotFoundException


class ExpenseService:
    """Service class executing business logic routines for managing expenses."""

    def __init__(self, repository: IExpenseRepository):
        """Initialize the service with a given repository dependency.

        Args:
            repository: An implementation of IExpenseRepository.
        """
        self.repository = repository

    async def create_expense(
        self, title: str, amount: Decimal, category: str, date_incurred: Any
    ) -> Expense:
        """Create a new expense, save it to storage, and return the model.

        Args:
            title: The name/title of the expense.
            amount: The Decimal amount.
            category: Category classification.
            date_incurred: The date of the expense.

        Returns:
            Expense: The newly created and saved Expense domain object.
        """
        expense = Expense(
            title=title,
            amount=amount,
            category=category,
            date=date_incurred,
        )
        return await self.repository.add(expense)

    async def get_expenses(self, category: Optional[str] = None) -> List[Expense]:
        """Retrieve expenses, optionally filtered by category.

        Args:
            category: Optional category filter string.

        Returns:
            List[Expense]: List of filtered or all Expense domain objects.
        """
        expenses = await self.repository.get_all()
        if category:
            # Category search is case-sensitive or standard matching as requested
            # The spec says: GET /expenses?category=Food -> return only Food.
            # We'll use exact matching to be safe and predictable.
            return [e for e in expenses if e.category == category]
        return expenses

    async def get_summary(self) -> Dict[str, Any]:
        """Calculate total spend and breakdown by categories using Decimal precision.

        Returns:
            Dict[str, Any]: A dictionary with 'total' (Decimal) and
                            'categories' (dict of category to Decimal).
        """
        expenses = await self.repository.get_all()
        
        total = Decimal("0.00")
        categories: Dict[str, Decimal] = {}
        
        for exp in expenses:
            total += exp.amount
            categories[exp.category] = categories.get(exp.category, Decimal("0.00")) + exp.amount
            
        return {
            "total": total,
            "categories": categories,
        }

    async def delete_expense(self, expense_id: UUID) -> None:
        """Delete an expense by UUID, raising an exception if not found.

        Args:
            expense_id: The UUID of the target expense.

        Raises:
            ExpenseNotFoundException: If the expense does not exist.
        """
        success = await self.repository.delete(expense_id)
        if not success:
            raise ExpenseNotFoundException(expense_id)


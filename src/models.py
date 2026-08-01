"""Domain models for the Smart Expense Tracker API.

This module defines pure Python domain models to represent core business entities.
These classes are framework-agnostic to enable future database/framework migrations.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Dict
from uuid import UUID, uuid4


@dataclass
class Expense:
    """Domain model representing a personal expense.

    Attributes:
        title: The name/title of the expense (e.g. "Food").
        amount: The monetary value of the expense (stored with Decimal precision).
        category: The category classification (e.g. "Travel").
        date: The date when the expense was incurred.
        id: Unique identifier for the expense (default is a random UUID4).
    """
    title: str
    amount: Decimal
    category: str
    date: date
    id: UUID = field(default_factory=uuid4)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the Expense instance to a dictionary representation.

        Returns:
            Dict[str, Any]: The dictionary containing serialized fields.
        """
        return {
            "id": self.id,
            "title": self.title,
            "amount": self.amount,
            "category": self.category,
            "date": self.date,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Expense":
        """Create an Expense instance from a dictionary.

        Args:
            data: A dictionary containing the fields.

        Returns:
            Expense: An initialized instance of the Expense domain model.
        """
        # Ensure UUID is parsed from string if necessary
        expense_id = data.get("id")
        if isinstance(expense_id, str):
            expense_id = UUID(expense_id)
        elif expense_id is None:
            expense_id = uuid4()

        # Ensure date is parsed from string if necessary
        expense_date = data["date"]
        if isinstance(expense_date, str):
            expense_date = date.fromisoformat(expense_date)

        # Ensure amount is parsed to Decimal
        expense_amount = data["amount"]
        if not isinstance(expense_amount, Decimal):
            expense_amount = Decimal(str(expense_amount))

        return cls(
            id=expense_id,
            title=data["title"],
            amount=expense_amount,
            category=data["category"],
            date=expense_date,
        )

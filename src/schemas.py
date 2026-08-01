"""Schemas module containing Pydantic v2 models for validation.

This module defines request and response models, enforcing input validation constraints.
"""

import re
from datetime import date
from decimal import Decimal
from typing import Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class ExpenseCreate(BaseModel):
    """Schema representing request payload for creating an expense."""

    title: str = Field(..., min_length=1, description="Title of the expense")
    amount: Decimal = Field(..., description="Expense amount, must be greater than 0")
    category: str = Field(..., min_length=1, description="Category classification")
    date: date = Field(..., description="Date of the expense in YYYY-MM-DD format")

    @field_validator("title")
    @classmethod
    def validate_title(cls, val: str) -> str:
        """Ensure title is not empty or containing only whitespace."""
        stripped = val.strip()
        if not stripped:
            raise ValueError("Title cannot be empty")
        return stripped

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, val: Decimal) -> Decimal:
        """Ensure amount is strictly positive (> 0)."""
        if val <= Decimal("0"):
            raise ValueError("Amount must be greater than 0")
        return val

    @field_validator("category")
    @classmethod
    def validate_category(cls, val: str) -> str:
        """Ensure category is not empty or containing only whitespace."""
        stripped = val.strip()
        if not stripped:
            raise ValueError("Category cannot be empty")
        return stripped

    @field_validator("date", mode="before")
    @classmethod
    def validate_date_format(cls, val: Any) -> Any:
        """Strictly validate YYYY-MM-DD string format to prevent alternative date shapes."""
        if isinstance(val, str):
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", val):
                raise ValueError("Date must be in exact YYYY-MM-DD format")
        return val

    model_config = {
        "json_schema_extra": {
            "example": {
                "title": "Food",
                "amount": 250.00,
                "category": "Food",
                "date": "2026-07-31",
            }
        }
    }


class ExpenseResponse(BaseModel):
    """Schema representing response payload for an expense."""

    id: UUID = Field(..., description="Unique identifier (UUID4) of the expense")
    title: str = Field(..., description="Title of the expense")
    amount: Decimal = Field(..., description="Monetary value")
    category: str = Field(..., description="Category classification")
    date: date = Field(..., description="Date incurred")

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "7bf3b0f2-b88a-442b-980b-1662c129206d",
                "title": "Food",
                "amount": 250.00,
                "category": "Food",
                "date": "2026-07-31",
            }
        },
    }


class ExpenseSummaryResponse(BaseModel):
    """Schema representing response payload for expense summary statistics."""

    total: Decimal = Field(..., description="Total amount across all expenses")
    categories: Dict[str, Decimal] = Field(
        ..., description="Total amount breakdown grouped by category"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "total": 12500.00,
                "categories": {
                    "Food": 4000.00,
                    "Travel": 5000.00,
                    "Shopping": 3500.00,
                },
            }
        }
    }



class HealthResponse(BaseModel):
    """Schema representing the application health status."""

    status: str = Field(..., description="Health status indicator")

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "healthy"
            }
        }
    }


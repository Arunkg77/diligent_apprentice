"""Utility module containing constants, custom exceptions, JSON serializers, and middlewares.

This module provides common utilities to keep the codebase DRY and maintainable.
"""

import time
import json
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable
from uuid import UUID
from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

# Configure logger
logger = logging.getLogger("smart_expense_tracker")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
formatter = logging.Formatter(
    "[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
)
handler.setFormatter(formatter)
if not logger.handlers:
    logger.addHandler(handler)

# --- Centralized Constants ---
# HTTP Status Constants (FastAPI status module wrappers)
STATUS_OK = status.HTTP_200_OK
STATUS_CREATED = status.HTTP_201_CREATED
STATUS_NO_CONTENT = status.HTTP_204_NO_CONTENT
STATUS_BAD_REQUEST = status.HTTP_400_BAD_REQUEST
STATUS_NOT_FOUND = status.HTTP_404_NOT_FOUND
STATUS_UNPROCESSABLE_ENTITY = status.HTTP_422_UNPROCESSABLE_ENTITY
STATUS_INTERNAL_SERVER_ERROR = status.HTTP_500_INTERNAL_SERVER_ERROR

# Error Messages
ERROR_EXPENSE_NOT_FOUND = "Expense with ID '{id}' not found."
ERROR_FILE_CORRUPTED = "The storage file is corrupted and could not be loaded."
ERROR_DUPLICATE_ID = "Expense with ID '{id}' already exists."

# General Configuration
DEFAULT_STORAGE_FILE = "src/expenses.json"


# --- Custom Exceptions ---
class ExpenseTrackerException(Exception):
    """Base exception class for all custom errors in the application."""
    pass


class ExpenseNotFoundException(ExpenseTrackerException):
    """Raised when an expense cannot be located in storage."""

    def __init__(self, expense_id: UUID | str):
        super().__init__(ERROR_EXPENSE_NOT_FOUND.format(id=expense_id))
        self.expense_id = expense_id


class DatabaseCorruptionException(ExpenseTrackerException):
    """Raised when the storage file is corrupted."""

    def __init__(self, message: str = ERROR_FILE_CORRUPTED):
        super().__init__(message)


# --- Custom JSON Serialization Helpers ---
class EnhancedJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder to handle Decimal, UUID, and date objects."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            # Serialize Decimal to string to prevent floating-point precision loss
            # in the stored file, but parse it back to Decimal on read.
            return str(obj)
        if isinstance(obj, UUID):
            return str(obj)
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        return super().default(obj)


def custom_json_dumps(obj: Any) -> str:
    """Serialize object to JSON string using the custom encoder."""
    return json.dumps(obj, cls=EnhancedJSONEncoder, indent=4)


def custom_json_loads(json_str: str) -> Any:
    """Deserialize JSON string, mapping floating-point numbers/decimal strings to Decimal."""
    return json.loads(json_str, parse_float=Decimal)


# --- Request Logging Middleware ---
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for logging HTTP requests and response times."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Any]
    ) -> Response:
        start_time = time.perf_counter()
        
        # Capture request info
        client_host = request.client.host if request.client else "unknown"
        method = request.method
        path = request.url.path
        
        logger.info(
            "Incoming request: %s %s from %s", method, path, client_host
        )
        
        try:
            response = await call_next(request)
            process_time = time.perf_counter() - start_time
            logger.info(
                "Completed request: %s %s | Status: %d | Time: %.4fs",
                method,
                path,
                response.status_code,
                process_time,
            )
            return response
        except Exception as exc:
            process_time = time.perf_counter() - start_time
            logger.exception(
                "Failed request: %s %s | Exception: %s | Time: %.4fs",
                method,
                path,
                str(exc),
                process_time,
            )
            raise exc

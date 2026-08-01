"""Main application entrypoint.

This module initializes the FastAPI application, registers routes,
configures CORS and logging middlewares, and sets up global exception handlers.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from src.routes import router
from src.utils import (
    DatabaseCorruptionException,
    ExpenseNotFoundException,
    RequestLoggingMiddleware,
    STATUS_INTERNAL_SERVER_ERROR,
    STATUS_NOT_FOUND,
    STATUS_UNPROCESSABLE_ENTITY,
    logger,
)

# Initialize the FastAPI app
# Setting title, version and description for Swagger/OpenAPI docs
app = FastAPI(
    title="Smart Expense Tracker API",
    description=(
        "A production-grade, asynchronous REST API for managing personal expenses. "
        "Built with FastAPI, Pydantic v2, and thread-safe JSON storage. "
        "Features high-precision Decimal financial calculations and "
        "concurrency-safe file atomic operations."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# --- Register Middlewares ---
# 1. CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Support CORS for all domains
    allow_credentials=True,
    allow_methods=["*"],  # Support GET, POST, DELETE, OPTIONS, etc.
    allow_headers=["*"],
)

# 2. Custom Request Logging Middleware
app.add_middleware(RequestLoggingMiddleware)


# --- Register Global Exception Handlers ---
@app.exception_handler(ExpenseNotFoundException)
async def expense_not_found_exception_handler(
    request: Request, exc: ExpenseNotFoundException
) -> JSONResponse:
    """Handle ExpenseNotFoundException by returning 404 Not Found."""
    logger.warning("Expense not found error: %s on path %s", str(exc), request.url.path)
    return JSONResponse(
        status_code=STATUS_NOT_FOUND,
        content={"detail": str(exc)},
    )


@app.exception_handler(DatabaseCorruptionException)
async def database_corruption_exception_handler(
    request: Request, exc: DatabaseCorruptionException
) -> JSONResponse:
    """Handle DatabaseCorruptionException by returning 500 Internal Server Error."""
    logger.critical("Database corruption error: %s on path %s", str(exc), request.url.path)
    return JSONResponse(
        status_code=STATUS_INTERNAL_SERVER_ERROR,
        content={"detail": str(exc)},
    )


@app.exception_handler(ValueError)
async def value_error_handler(
    request: Request, exc: ValueError
) -> JSONResponse:
    """Handle ValueError (e.g. invalid inputs, duplicate IDs) by returning 422 Unprocessable Entity."""
    logger.warning("Value error encountered: %s on path %s", str(exc), request.url.path)
    return JSONResponse(
        status_code=STATUS_UNPROCESSABLE_ENTITY,
        content={"detail": str(exc)},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic schema validation failures by returning 422 Unprocessable Entity."""
    logger.warning(
        "Schema validation failure: %s on path %s", str(exc.errors()), request.url.path
    )
    # Re-structure errors nicely for response payload
    return JSONResponse(
        status_code=STATUS_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )


# --- Register Routes ---
app.include_router(router)

# Smart Expense Tracker API

A production-quality, asynchronous REST API for managing personal expenses. This service is designed using Clean Architecture principles, leveraging python type hinting, high-precision decimal calculations, thread-safe memory locking, and atomic OS file operations to prevent database corruption.

---

## Architecture Overview

This project is structured around the **Repository Pattern** and a decoupled **Service Layer** to achieve clean separation of concerns, high cohesion, and low coupling.

```
your-repo/
├── README.md              # Setup and running instructions
├── AI_NOTES.md           # AI collaboration documentation
├── requirements.txt       # Python package dependencies
├── .gitignore             # Standard gitignore configurations
├── src/
│   ├── main.py            # FastAPI entrypoint, middlewares, error handlers
│   ├── models.py          # Domain representation of Expense (pure python dataclass)
│   ├── schemas.py         # Pydantic v2 Request/Response validation schemas
│   ├── storage.py         # Thread/Process-safe Repository implementation
│   ├── services.py        # Business logic / Service orchestration layer
│   ├── routes.py          # FastAPI APIRouter handlers with OpenAPI configuration
│   ├── utils.py          # Centralized constants, exceptions, custom JSON helper
│   └── expenses.json      # JSON persistence file (auto-creates if missing)
│
└── tests/                 # Integration test suite using Pytest and HTTPX
    ├── test_add.py        # Creation and input validation tests
    ├── test_delete.py     # Deleting and error code validation tests
    ├── test_filter.py     # GET filtering by category tests
    ├── test_total.py      # Aggregation summary verification tests
    └── test_api.py        # Health, CORS, and Exception handling tests
```

### Components and Separation
1. **Domain Model (`src/models.py`)**: Pure python dataclass `Expense`. It is completely framework-agnostic.
2. **Data Validation (`src/schemas.py`)**: Pydantic v2 schemas that enforce request body validations (e.g. title not empty, amount > 0, date in `YYYY-MM-DD` format).
3. **Repository Layer (`src/storage.py`)**: Implements `IExpenseRepository`. Operates under a shared-read / exclusive-write system lock to ensure that multiple worker processes or thread pools can safely read and write the JSON file without collision or corruption.
4. **Service Layer (`src/services.py`)**: Acts as a bridge between the routing layer and repository. Responsible for logic like aggregating totals, filtering categories, and returning precision math values using the `decimal.Decimal` module.
5. **API Layer (`src/routes.py` & `src/main.py`)**: FastAPI controller routers defining routing, status codes, OpenAPI metadata (descriptions, tags, examples), and global error handlers.

---

## Design Decisions

### 1. Concurrency and OS File Safety
Writing to a JSON file concurrently is a major vector for file truncation and corruption. To resolve this:
- **Async Concurrency**: An `asyncio.Lock` protects critical sections inside the event loop.
- **Process Concurrency**: Using the `portalocker` library, the database operations acquire cross-process OS locks (`LOCK_SH` for shared reads, `LOCK_EX` for exclusive writes) on a dedicated lock file (`src/expenses.lock`).
- **Atomic Writes**: Data is written to `src/expenses.json.tmp` first. Once writing completes, an atomic `os.replace` replaces the production JSON file. This guarantees that incomplete file writes (due to system crashes or power losses) never corrupt the live database.

### 2. High-Precision Calculations
To avoid Python's binary floating-point inaccuracies (e.g., `0.1 + 0.2 = 0.30000000000000004`), the API stores and manipulates currency amounts using the `decimal.Decimal` class.
- Schema deserialization converts inputs directly to `Decimal`.
- The storage engine uses `parse_float=Decimal` inside `json.load` to guarantee floating point quantities in JSON are read back with infinite precision.

---

## Installation & Setup

Ensure you have **Python 3.12** or higher installed.

### 1. Create a Virtual Environment
Navigate to the root directory and create a virtual environment:

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
Install all package requirements:
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## Running the Server
Start the local development server using **Uvicorn**:
```bash
uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```
- The API will be active at `http://127.0.0.1:8000`
- Interactive API Documentation (Swagger UI) is available at: **`http://127.0.0.1:8000/docs`**

---

## Running the Test Suite
All tests are implemented using `pytest` and `httpx.AsyncClient`. 

To run the full suite:
```bash
pytest -v
```

To run with coverage (if `pytest-cov` is installed):
```bash
pytest --cov=src -v
```

---

## API Examples

### 1. Health Check
* **Request**: `GET /health`
* **Response** (`200 OK`):
```json
{
  "status": "healthy"
}
```

### 2. Add an Expense
* **Request**: `POST /expenses`
* **Body**:
```json
{
  "title": "Food",
  "amount": 250.00,
  "category": "Food",
  "date": "2026-07-31"
}
```
* **Response** (`201 Created`):
```json
{
  "id": "e30dd9fb-38e7-4b53-a551-5b7fb6a188f6",
  "title": "Food",
  "amount": "250.00",
  "category": "Food",
  "date": "2026-07-31"
}
```

### 3. Get All Expenses
* **Request**: `GET /expenses`
* **Response** (`200 OK`):
```json
[
  {
    "id": "e30dd9fb-38e7-4b53-a551-5b7fb6a188f6",
    "title": "Food",
    "amount": "250.00",
    "category": "Food",
    "date": "2026-07-31"
  }
]
```

### 4. Filter Expenses by Category
* **Request**: `GET /expenses?category=Food`
* **Response** (`200 OK`):
```json
[
  {
    "id": "e30dd9fb-38e7-4b53-a551-5b7fb6a188f6",
    "title": "Food",
    "amount": "250.00",
    "category": "Food",
    "date": "2026-07-31"
  }
]
```

### 5. Get Expenses Summary
* **Request**: `GET /expenses/summary`
* **Response** (`200 OK`):
```json
{
  "total": "250.00",
  "categories": {
    "Food": "250.00"
  }
}
```

### 6. Delete an Expense
* **Request**: `DELETE /expenses/e30dd9fb-38e7-4b53-a551-5b7fb6a188f6`
* **Response** (`204 No Content`):
*(Empty body)*

---

## Future Improvements
1. **Persistent Database Engine**: Migrate the `IExpenseRepository` implementation from JSON to an async ORM (like Tortoise or SQL Alchemy) pointing to a Postgres database.
2. **User Authentication**: Secure endpoints with JWT Bearer tokens (OAuth2 compatibility).
3. **Pagination**: Implement cursor-based pagination on `GET /expenses` to scale with millions of records.
4. **Enhanced Categorization**: Add full CRUD endpoints for custom categories.

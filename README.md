# Order Management API

A small but complete Order Management REST API built with **FastAPI**, **SQLAlchemy** and **SQLite**.
It supports creating orders, adding products, moving an order through its lifecycle, and returning a
full price breakdown (subtotal, 10% discount, fixed ₹50 shipping and the final total).

The project is intentionally compact: it is a reference example of a layered FastAPI service with a
clean separation between HTTP routes, business logic, ORM models, validation schemas and tests.

---

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | Create an order | `POST /api/v1/orders` |
| 2 | Retrieve an order by ID | `GET /api/v1/orders/{order_id}` |
| 3 | List all orders (pagination + status filter) | `GET /api/v1/orders` |
| 4 | Update order status | `PATCH /api/v1/orders/{order_id}/status` |
| 5 | Add multiple products to an order | `POST /api/v1/orders/{order_id}/items` |
| 6 | Subtotal, 10% discount, fixed ₹50 shipping | `app/services/pricing.py` |
| 7 | Final order total | `app/services/pricing.py` |
| 8 | Validation of prices, quantities and status | Pydantic schemas + service rules |
| 9 | Persistence in SQLite | `app/models.py`, `app/database.py` |

## Technology

- Python 3.11+ (tested on 3.13)
- FastAPI + Uvicorn
- Pydantic v2
- SQLAlchemy 2.0 ORM
- SQLite
- Pytest

## Project structure

```
.
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app factory, lifespan, /health
│   ├── config.py               # Settings (DATABASE_URL, app metadata)
│   ├── database.py             # Engine, session factory, get_db dependency
│   ├── enums.py                # OrderStatus enum
│   ├── models.py               # Order and OrderItem ORM models
│   ├── schemas.py              # Request/response Pydantic models
│   ├── api/
│   │   ├── errors.py           # Domain exception -> HTTP response mapping
│   │   └── routes/
│   │       └── orders.py       # Order endpoints
│   └── services/
│       ├── pricing.py          # Pure pricing/calculation functions
│       └── order_service.py    # Business logic and state transitions
├── tests/
│   ├── conftest.py             # In-memory database + API client fixtures
│   ├── test_calculations.py    # Unit tests for pricing rules
│   ├── test_orders_api.py      # API tests for every endpoint
│   ├── test_validation.py      # Request validation tests
│   └── test_persistence.py     # SQLite persistence tests
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
└── README.md
```

## Pricing rules

All money values are handled as `Decimal`, quantized to two decimal places with `ROUND_HALF_UP`.

```
line_total = unit_price × quantity
subtotal   = Σ line_total
discount   = 10% × subtotal
shipping   = ₹50.00 (fixed)
total      = subtotal − discount + shipping
```

Example — 2 × ₹2500.00 keyboard and 1 × ₹250.00 mouse pad:

```
subtotal = 5250.00
discount =  525.00   (10%)
shipping =   50.00
total    = 4775.00
```

## Installation

Clone the repository and install the dependencies in a virtual environment:

```bash
git clone https://github.com/anisrahmankhan/openhands-pilot-demo.git
cd openhands-pilot-demo

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements-dev.txt   # runtime + test dependencies
```

If you only want to run the service:

```bash
pip install -r requirements.txt
```

## Running the application

```bash
uvicorn app.main:app --reload
```

The server starts on <http://127.0.0.1:8000>. On startup the SQLite file `orders.db` is created
automatically in the project root.

| URL | Description |
|-----|-------------|
| <http://127.0.0.1:8000/docs> | Swagger UI (interactive documentation) |
| <http://127.0.0.1:8000/redoc> | ReDoc documentation |
| <http://127.0.0.1:8000/openapi.json> | Raw OpenAPI schema |
| <http://127.0.0.1:8000/health> | Health check |

### Configuration

| Environment variable | Default | Description |
|----------------------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./orders.db` | SQLAlchemy database URL |

```bash
DATABASE_URL=sqlite:///./local_orders.db uvicorn app.main:app --reload
```

## API reference

Base path: `/api/v1`

| Method | Path | Description | Success |
|--------|------|-------------|---------|
| `POST` | `/orders` | Create an order with one or more items | `201` |
| `GET` | `/orders` | List orders (`skip`, `limit`, `status`) | `200` |
| `GET` | `/orders/{order_id}` | Retrieve a single order | `200` |
| `PATCH` | `/orders/{order_id}/status` | Update the order status | `200` |
| `POST` | `/orders/{order_id}/items` | Add one or more products | `201` |

### Create an order

```bash
curl -X POST http://127.0.0.1:8000/api/v1/orders \
  -H "Content-Type: application/json" \
  -d '{
    "customer_name": "Asha Verma",
    "items": [
      {"product_name": "Mechanical Keyboard", "unit_price": 2500.00, "quantity": 2},
      {"product_name": "Mouse Pad", "unit_price": 250.00, "quantity": 1}
    ]
  }'
```

`201 Created`

```json
{
  "id": 1,
  "customer_name": "Asha Verma",
  "status": "PENDING",
  "items": [
    {
      "id": 1,
      "product_name": "Mechanical Keyboard",
      "unit_price": 2500.0,
      "quantity": 2,
      "line_total": 5000.0
    },
    {
      "id": 2,
      "product_name": "Mouse Pad",
      "unit_price": 250.0,
      "quantity": 1,
      "line_total": 250.0
    }
  ],
  "subtotal": 5250.0,
  "discount": 525.0,
  "shipping": 50.0,
  "total": 4775.0,
  "created_at": "2026-12-01T11:01:22.777479",
  "updated_at": "2026-12-01T11:01:22.777485"
}
```

### Retrieve an order

```bash
curl http://127.0.0.1:8000/api/v1/orders/1
```

`404 Not Found` when the order does not exist:

```json
{"detail": "Order 1 not found"}
```

### List orders

```bash
# Defaults: skip=0, limit=50
curl http://127.0.0.1:8000/api/v1/orders

# Pagination and status filter
curl "http://127.0.0.1:8000/api/v1/orders?skip=0&limit=10&status=CONFIRMED"
```

Returns a JSON array of orders ordered by `id`.

### Update order status

```bash
curl -X PATCH http://127.0.0.1:8000/api/v1/orders/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "CONFIRMED"}'
```

`200 OK` returns the updated order. An invalid transition returns `409 Conflict`:

```json
{"detail": "Cannot change status from PENDING to SHIPPED"}
```

### Add products to an order

```bash
curl -X POST http://127.0.0.1:8000/api/v1/orders/1/items \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"product_name": "USB-C Cable", "unit_price": 499.00, "quantity": 2},
      {"product_name": "Laptop Stand", "unit_price": 1500.50, "quantity": 1}
    ]
  }'
```

`201 Created` returns the order with the new items and recalculated totals. Items can only be added
while the order is `PENDING`; otherwise the API returns `409 Conflict`.

## Order status lifecycle

```
PENDING ──► CONFIRMED ──► SHIPPED ──► DELIVERED
   │            │
   └────────────┴──────► CANCELLED
```

- Allowed transitions: `PENDING → CONFIRMED | CANCELLED`, `CONFIRMED → SHIPPED | CANCELLED`,
  `SHIPPED → DELIVERED`.
- `DELIVERED` and `CANCELLED` are terminal states.
- Only `PENDING` orders accept new items.

## Validation rules

| Field | Rule | Failure |
|-------|------|---------|
| `customer_name` | required, 1–200 chars after trimming | `422` |
| `product_name` | required, 1–200 chars after trimming | `422` |
| `unit_price` | `> 0`, at most 10 digits, at most 2 decimals | `422` |
| `quantity` | integer, `1 ≤ quantity ≤ 1000` | `422` |
| `items` | at least 1 item, at most 100 per request | `422` |
| `status` | one of the five `OrderStatus` values and a valid transition | `422` / `409` |
| unknown fields | rejected (`extra="forbid"`) | `422` |
| `order_id` | positive integer | `422` |
| `skip` / `limit` | `skip ≥ 0`, `1 ≤ limit ≤ 100` | `422` |

Errors use FastAPI's standard format:

```json
{
  "detail": [
    {
      "type": "greater_than",
      "loc": ["body", "items", 0, "unit_price"],
      "msg": "Input should be greater than 0",
      "input": -5
    }
  ]
}
```

## Testing

```bash
pytest            # run the full suite
pytest -v         # verbose
pytest tests/test_calculations.py   # one module
```

The suite contains 81 tests and covers:

- **Order calculations** (`test_calculations.py`) — line totals, subtotal, 10% discount, fixed
  shipping, final total, half-up rounding, empty carts and invalid inputs.
- **API endpoints** (`test_orders_api.py`) — create, retrieve, list with pagination and filtering,
  status updates, adding items, full lifecycle, 404/409 responses and the OpenAPI schema.
- **Validation** (`test_validation.py`) — prices, quantities, names, item lists, statuses, unknown
  fields, path parameters and query parameters.
- **Persistence** (`test_persistence.py`) — real SQLite files, data surviving a new engine
  connection, status updates and added items persisted, cascade delete, independent orders.

Tests use an in-memory SQLite database (or a temporary file) so they never touch `orders.db`.

## Design notes

- **Routes stay thin.** Endpoints only translate HTTP to service calls and back.
- **Business rules live in services.** `order_service` owns state transitions and persistence;
  `pricing` is a pure module with no I/O, which makes the money rules trivially unit-testable.
- **Domain errors become HTTP errors in one place.** `app/api/errors.py` maps
  `OrderNotFoundError → 404` and `InvalidOrderStateError → 409`.
- **Money is `Decimal`.** Prices are stored in `Numeric(10, 2)` columns and rounded half-up;
  floats are only used at the JSON boundary.
- **Totals are computed, never stored.** They are derived from the items on read, so they can never
  drift out of sync with the order contents.

## Possible next steps

- Customer entity and authentication.
- Database migrations with Alembic.
- Order cancellation rules (e.g. restocking fees) and stock checks.
- Dockerfile and CI workflow.

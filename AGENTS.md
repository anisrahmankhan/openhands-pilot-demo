# Repository notes

Order Management REST API: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite, tested with pytest.

## Commands

```bash
pip install -r requirements-dev.txt   # runtime + test dependencies
pytest                                # full suite (should be all green)
uvicorn app.main:app --reload         # run locally, Swagger at /docs
```

## Layout

- `app/api/routes/` — HTTP layer only (validation + service calls)
- `app/services/` — business logic (`pricing.py` is pure, `order_service.py` owns persistence and
  status transitions)
- `app/models.py` — SQLAlchemy models; `app/schemas.py` — Pydantic contracts
- `app/api/errors.py` — domain exception → HTTP status mapping (404, 409)

## Conventions

- Money is `Decimal`, quantized to 2 decimals with `ROUND_HALF_UP`; floats only at the JSON boundary.
- Totals are computed from items on read, never stored.
- Tests use in-memory SQLite via the `get_db` dependency override in `tests/conftest.py`; never
  point tests at `orders.db`.

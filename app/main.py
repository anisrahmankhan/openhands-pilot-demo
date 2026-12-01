"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_exception_handlers
from app.api.routes import orders
from app.config import settings
from app.database import init_db

DESCRIPTION = """
A small order management service demonstrating a layered FastAPI architecture.

Pricing rules:

* Subtotal = sum of `unit_price * quantity` for every line item
* Discount = 10% of the subtotal
* Shipping = fixed ₹50
* Total = subtotal - discount + shipping
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description=DESCRIPTION,
        lifespan=lifespan,
    )
    register_exception_handlers(app)
    app.include_router(orders.router, prefix=settings.api_prefix)

    @app.get("/health", tags=["health"], summary="Service health check")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()

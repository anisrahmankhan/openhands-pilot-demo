"""HTTP endpoints for the order lifecycle."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import OrderStatus
from app.schemas import ItemsCreate, OrderCreate, OrderRead, OrderStatusUpdate
from app.services import order_service

router = APIRouter(prefix="/orders", tags=["orders"])

DbSession = Annotated[Session, Depends(get_db)]
OrderId = Annotated[int, Path(ge=1, description="Order identifier")]


@router.post(
    "",
    response_model=OrderRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an order",
)
def create_order(payload: OrderCreate, db: DbSession) -> OrderRead:
    order = order_service.create_order(db, payload)
    return OrderRead.from_order(order)


@router.get("", response_model=list[OrderRead], summary="List orders")
def list_orders(
    db: DbSession,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
) -> list[OrderRead]:
    orders = order_service.list_orders(db, skip=skip, limit=limit, status=order_status)
    return [OrderRead.from_order(order) for order in orders]


@router.get("/{order_id}", response_model=OrderRead, summary="Retrieve an order")
def get_order(order_id: OrderId, db: DbSession) -> OrderRead:
    return OrderRead.from_order(order_service.get_order(db, order_id))


@router.patch(
    "/{order_id}/status",
    response_model=OrderRead,
    summary="Update order status",
)
def update_order_status(
    order_id: OrderId, payload: OrderStatusUpdate, db: DbSession
) -> OrderRead:
    order = order_service.update_status(db, order_id, payload.status)
    return OrderRead.from_order(order)


@router.post(
    "/{order_id}/items",
    response_model=OrderRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add products to an order",
)
def add_order_items(order_id: OrderId, payload: ItemsCreate, db: DbSession) -> OrderRead:
    order = order_service.add_items(db, order_id, payload)
    return OrderRead.from_order(order)

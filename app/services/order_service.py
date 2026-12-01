"""Business logic for creating, reading and updating orders."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import OrderStatus
from app.models import Order, OrderItem
from app.schemas import ItemsCreate, OrderCreate, OrderItemCreate
from app.services.pricing import to_money

ALLOWED_STATUS_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}

MUTABLE_STATUSES = {OrderStatus.PENDING}


class OrderNotFoundError(Exception):
    """Raised when an order does not exist."""


class InvalidOrderStateError(Exception):
    """Raised when an operation is not allowed for the order's current state."""


def _build_item(payload: OrderItemCreate) -> OrderItem:
    return OrderItem(
        product_name=payload.product_name,
        unit_price=to_money(payload.unit_price),
        quantity=payload.quantity,
    )


def get_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} not found")
    return order


def list_orders(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    status: OrderStatus | None = None,
) -> list[Order]:
    stmt = select(Order).order_by(Order.id).offset(skip).limit(limit)
    if status is not None:
        stmt = stmt.where(Order.status == status)
    return list(db.scalars(stmt).all())


def create_order(db: Session, payload: OrderCreate) -> Order:
    order = Order(
        customer_name=payload.customer_name,
        status=OrderStatus.PENDING,
        items=[_build_item(item) for item in payload.items],
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def update_status(db: Session, order_id: int, new_status: OrderStatus) -> Order:
    order = get_order(db, order_id)
    allowed = ALLOWED_STATUS_TRANSITIONS[OrderStatus(order.status)]
    if new_status not in allowed:
        raise InvalidOrderStateError(
            f"Cannot change status from {order.status.value} to {new_status.value}"
        )
    order.status = new_status
    db.commit()
    db.refresh(order)
    return order


def add_items(db: Session, order_id: int, payload: ItemsCreate) -> Order:
    order = get_order(db, order_id)
    if OrderStatus(order.status) not in MUTABLE_STATUSES:
        raise InvalidOrderStateError(
            f"Items can only be added while the order is {OrderStatus.PENDING.value}"
        )
    order.items.extend(_build_item(item) for item in payload.items)
    # Touching the parent row keeps updated_at meaningful when only children change.
    order.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)
    return order

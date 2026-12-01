"""Pydantic schemas for request validation and response serialisation."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, StringConstraints

from app.enums import OrderStatus
from app.models import Order
from app.services.pricing import calculate_totals, to_money

Money = Annotated[
    Decimal,
    PlainSerializer(float, return_type=float, when_used="json"),
]

ProductName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class OrderItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_name: ProductName
    unit_price: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
    quantity: Annotated[int, Field(ge=1, le=1000)]


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    ]
    items: Annotated[list[OrderItemCreate], Field(min_length=1, max_length=100)]


class OrderStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class ItemsCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: Annotated[list[OrderItemCreate], Field(min_length=1, max_length=100)]


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_name: str
    unit_price: Money
    quantity: int
    line_total: Money


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    status: OrderStatus
    items: list[OrderItemRead]
    subtotal: Money
    discount: Money
    shipping: Money
    total: Money
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_order(cls, order: Order) -> "OrderRead":
        totals = calculate_totals(list(order.items))
        return cls(
            id=order.id,
            customer_name=order.customer_name,
            status=order.status,
            items=[OrderItemRead.model_validate(item) for item in order.items],
            subtotal=to_money(totals.subtotal),
            discount=to_money(totals.discount),
            shipping=to_money(totals.shipping),
            total=to_money(totals.total),
            created_at=order.created_at,
            updated_at=order.updated_at,
        )

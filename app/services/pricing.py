"""Order pricing rules: line totals, subtotal, 10% discount and fixed shipping."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

DISCOUNT_RATE = Decimal("0.10")
SHIPPING_FEE = Decimal("50.00")
_CENTS = Decimal("0.01")


class PricedLine(Protocol):
    """Anything that carries a unit price and a quantity."""

    unit_price: Decimal
    quantity: int


@dataclass(frozen=True)
class OrderTotals:
    subtotal: Decimal
    discount: Decimal
    shipping: Decimal
    total: Decimal


def to_money(value: Decimal | int | float | str) -> Decimal:
    """Round a value to two decimal places using commercial rounding."""
    return Decimal(value).quantize(_CENTS, rounding=ROUND_HALF_UP)


def calculate_line_total(unit_price: Decimal, quantity: int) -> Decimal:
    """Total for one line item: unit price multiplied by quantity."""
    if unit_price <= 0:
        raise ValueError("unit_price must be greater than zero")
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    return to_money(Decimal(unit_price) * quantity)


def calculate_subtotal(lines: list[PricedLine]) -> Decimal:
    """Sum of all line totals before discount and shipping."""
    return to_money(
        sum(
            (calculate_line_total(line.unit_price, line.quantity) for line in lines),
            Decimal("0.00"),
        )
    )


def calculate_discount(subtotal: Decimal) -> Decimal:
    """Flat 10% discount applied to the subtotal."""
    if subtotal < 0:
        raise ValueError("subtotal cannot be negative")
    return to_money(Decimal(subtotal) * DISCOUNT_RATE)


def calculate_shipping() -> Decimal:
    """Shipping is a fixed fee, independent of the cart size."""
    return SHIPPING_FEE


def calculate_totals(lines: list[PricedLine]) -> OrderTotals:
    """Full price breakdown for a set of line items."""
    subtotal = calculate_subtotal(lines)
    shipping = calculate_shipping()
    discount = calculate_discount(subtotal + shipping)
    return OrderTotals(
        subtotal=subtotal,
        discount=discount,
        shipping=shipping,
        total=to_money(subtotal - discount + shipping),
    )

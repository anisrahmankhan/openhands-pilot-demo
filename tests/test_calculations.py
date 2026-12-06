"""Unit tests for the pricing rules."""

from decimal import Decimal

import pytest

from app.services.pricing import (
    DISCOUNT_RATE,
    SHIPPING_FEE,
    OrderTotals,
    calculate_discount,
    calculate_line_total,
    calculate_shipping,
    calculate_subtotal,
    calculate_totals,
    to_money,
)


class Line:
    def __init__(self, unit_price: str, quantity: int) -> None:
        self.unit_price = Decimal(unit_price)
        self.quantity = quantity


def test_line_total_multiplies_price_by_quantity() -> None:
    assert calculate_line_total(Decimal("199.99"), 3) == Decimal("599.97")


def test_line_total_rounds_half_up_to_two_decimals() -> None:
    assert calculate_line_total(Decimal("10.005"), 1) == Decimal("10.01")


def test_to_money_quantizes_to_two_decimals() -> None:
    assert to_money("123.456") == Decimal("123.46")
    assert to_money(10) == Decimal("10.00")


def test_subtotal_sums_all_line_totals() -> None:
    lines = [Line("100.00", 2), Line("49.50", 1), Line("5.25", 4)]
    assert calculate_subtotal(lines) == Decimal("270.50")


def test_subtotal_of_no_lines_is_zero() -> None:
    assert calculate_subtotal([]) == Decimal("0.00")


def test_discount_is_ten_percent_of_subtotal() -> None:
    assert DISCOUNT_RATE == Decimal("0.10")
    assert calculate_discount(Decimal("1000.00")) == Decimal("100.00")


def test_discount_rounds_half_up() -> None:
    assert calculate_discount(Decimal("99.95")) == Decimal("10.00")


def test_shipping_is_fixed_fifty() -> None:
    assert SHIPPING_FEE == Decimal("50.00")
    assert calculate_shipping() == Decimal("50.00")


def test_totals_combine_subtotal_discount_and_shipping() -> None:
    totals = calculate_totals([Line("500.00", 2), Line("250.00", 1)])

    assert isinstance(totals, OrderTotals)
    assert totals.subtotal == Decimal("1250.00")
    assert totals.discount == Decimal("125.00")
    assert totals.shipping == Decimal("50.00")
    assert totals.total == Decimal("1175.00")


def test_totals_for_empty_cart_are_just_shipping() -> None:
    totals = calculate_totals([])

    assert totals.subtotal == Decimal("0.00")
    assert totals.discount == Decimal("0.00")
    assert totals.total == Decimal("50.00")


def test_totals_are_exact_for_awkward_prices() -> None:
    totals = calculate_totals([Line("19.99", 3)])

    assert totals.subtotal == Decimal("59.97")
    assert totals.discount == Decimal("6.00")
    assert totals.total == Decimal("103.97")


def test_discount_is_applied_to_subtotal_only() -> None:
    """The discount base is the item subtotal, never subtotal + shipping.

    Regression test for the bug fixed on experiment/fix-pricing-bug, where the
    discount was computed from subtotal + shipping and a ₹1000 order received a
    ₹105 discount and a ₹945 total instead of ₹100 and ₹950.
    """
    totals = calculate_totals([Line("1000.00", 1)])

    assert totals.subtotal == Decimal("1000.00")
    assert totals.shipping == Decimal("50.00")
    assert totals.discount == Decimal("100.00")
    assert totals.total == Decimal("950.00")
    assert totals.discount == calculate_discount(totals.subtotal)


@pytest.mark.parametrize(
    ("unit_price", "quantity", "subtotal", "discount", "total"),
    [
        ("1000.00", 1, "1000.00", "100.00", "950.00"),
        ("250.50", 2, "501.00", "50.10", "500.90"),
        ("19.99", 3, "59.97", "6.00", "103.97"),
        ("0.05", 1, "0.05", "0.01", "50.04"),
    ],
)
def test_discount_never_includes_shipping(
    unit_price: str, quantity: int, subtotal: str, discount: str, total: str
) -> None:
    totals = calculate_totals([Line(unit_price, quantity)])

    assert totals.subtotal == Decimal(subtotal)
    assert totals.discount == Decimal(discount)
    assert totals.shipping == SHIPPING_FEE
    assert totals.total == Decimal(total)
    assert totals.discount == calculate_discount(totals.subtotal)
    assert totals.total == totals.subtotal - totals.discount + totals.shipping


def test_discount_scales_with_cart_while_shipping_stays_fixed() -> None:
    small = calculate_totals([Line("100.00", 1)])
    large = calculate_totals([Line("5000.00", 4)])

    assert small.shipping == SHIPPING_FEE
    assert large.shipping == SHIPPING_FEE
    assert small.discount == Decimal("10.00")
    assert large.discount == Decimal("2000.00")


@pytest.mark.parametrize("price", ["0", "-1", "-0.01"])
def test_line_total_rejects_non_positive_price(price: str) -> None:
    with pytest.raises(ValueError, match="unit_price"):
        calculate_line_total(Decimal(price), 1)


@pytest.mark.parametrize("quantity", [0, -1])
def test_line_total_rejects_non_positive_quantity(quantity: int) -> None:
    with pytest.raises(ValueError, match="quantity"):
        calculate_line_total(Decimal("10.00"), quantity)


def test_discount_rejects_negative_subtotal() -> None:
    with pytest.raises(ValueError, match="subtotal"):
        calculate_discount(Decimal("-1.00"))

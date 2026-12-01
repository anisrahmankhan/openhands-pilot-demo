"""Validation tests for request payloads and query parameters."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

ORDERS_URL = "/api/v1/orders"


def order_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "customer_name": "Test Customer",
        "items": [{"product_name": "Notebook", "unit_price": 100.00, "quantity": 1}],
    }
    payload.update(overrides)
    return payload


def item_payload(**overrides: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "product_name": "Notebook",
        "unit_price": 100.00,
        "quantity": 1,
    }
    item.update(overrides)
    return item


def assert_validation_error(response: Any, field: str) -> None:
    assert response.status_code == 422, response.text
    errors = response.json()["detail"]
    assert any(field in str(error["loc"]) for error in errors), errors


@pytest.mark.parametrize("price", [0, -1, -99.99])
def test_non_positive_price_is_rejected(client: TestClient, price: float) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(unit_price=price)])
    )

    assert_validation_error(response, "unit_price")


def test_price_with_too_many_decimals_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(unit_price=10.999)])
    )

    assert_validation_error(response, "unit_price")


def test_price_above_maximum_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(unit_price=100000000.00)])
    )

    assert_validation_error(response, "unit_price")


@pytest.mark.parametrize("quantity", [0, -3])
def test_non_positive_quantity_is_rejected(client: TestClient, quantity: int) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(quantity=quantity)])
    )

    assert_validation_error(response, "quantity")


def test_excessive_quantity_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(quantity=1001)])
    )

    assert_validation_error(response, "quantity")


def test_fractional_quantity_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(quantity=1.5)])
    )

    assert_validation_error(response, "quantity")


def test_missing_customer_name_is_rejected(client: TestClient) -> None:
    payload = order_payload()
    del payload["customer_name"]

    response = client.post(ORDERS_URL, json=payload)

    assert_validation_error(response, "customer_name")


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_customer_name_is_rejected(client: TestClient, name: str) -> None:
    response = client.post(ORDERS_URL, json=order_payload(customer_name=name))

    assert_validation_error(response, "customer_name")


def test_blank_product_name_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL, json=order_payload(items=[item_payload(product_name="   ")])
    )

    assert_validation_error(response, "product_name")


def test_empty_items_list_is_rejected(client: TestClient) -> None:
    response = client.post(ORDERS_URL, json=order_payload(items=[]))

    assert_validation_error(response, "items")


def test_missing_items_is_rejected(client: TestClient) -> None:
    payload = order_payload()
    del payload["items"]

    response = client.post(ORDERS_URL, json=payload)

    assert_validation_error(response, "items")


def test_unknown_field_is_rejected(client: TestClient) -> None:
    response = client.post(ORDERS_URL, json=order_payload(unexpected="value"))

    assert_validation_error(response, "unexpected")


def test_missing_unit_price_is_rejected(client: TestClient) -> None:
    item = item_payload()
    del item["unit_price"]

    response = client.post(ORDERS_URL, json=order_payload(items=[item]))

    assert_validation_error(response, "unit_price")


def test_unknown_order_status_is_rejected(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=order_payload()).json()

    response = client.patch(
        f"{ORDERS_URL}/{created['id']}/status", json={"status": "REFUNDED"}
    )

    assert_validation_error(response, "status")


def test_missing_status_field_is_rejected(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=order_payload()).json()

    response = client.patch(f"{ORDERS_URL}/{created['id']}/status", json={})

    assert_validation_error(response, "status")


def test_add_items_with_invalid_payload_is_rejected(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=order_payload()).json()

    response = client.post(
        f"{ORDERS_URL}/{created['id']}/items",
        json={"items": [item_payload(unit_price=-5)]},
    )

    assert_validation_error(response, "unit_price")


def test_add_items_with_empty_list_is_rejected(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=order_payload()).json()

    response = client.post(f"{ORDERS_URL}/{created['id']}/items", json={"items": []})

    assert_validation_error(response, "items")


@pytest.mark.parametrize(
    ("params", "field"),
    [({"limit": 0}, "limit"), ({"limit": 101}, "limit"), ({"skip": -1}, "skip")],
)
def test_invalid_pagination_params_are_rejected(
    client: TestClient, params: dict[str, Any], field: str
) -> None:
    response = client.get(ORDERS_URL, params=params)

    assert_validation_error(response, field)


def test_invalid_status_filter_is_rejected(client: TestClient) -> None:
    response = client.get(ORDERS_URL, params={"status": "REFUNDED"})

    assert_validation_error(response, "status")


def test_invalid_json_body_is_rejected(client: TestClient) -> None:
    response = client.post(
        ORDERS_URL,
        content="{not json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422

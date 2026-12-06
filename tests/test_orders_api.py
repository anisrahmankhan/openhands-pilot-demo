"""API tests covering every order endpoint."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

ORDERS_URL = "/api/v1/orders"

SAMPLE_ORDER: dict[str, Any] = {
    "customer_name": "Asha Verma",
    "items": [
        {"product_name": "Mechanical Keyboard", "unit_price": 2500.00, "quantity": 2},
        {"product_name": "Mouse Pad", "unit_price": 250.00, "quantity": 1},
    ],
}


def create_order(client: TestClient, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    response = client.post(ORDERS_URL, json=payload or SAMPLE_ORDER)
    assert response.status_code == 201, response.text
    return response.json()


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_order_returns_computed_totals(client: TestClient) -> None:
    body = create_order(client)

    assert body["id"] == 1
    assert body["customer_name"] == "Asha Verma"
    assert body["status"] == "PENDING"
    assert len(body["items"]) == 2
    assert body["subtotal"] == 5250.0
    assert body["discount"] == 525.0
    assert body["shipping"] == 50.0
    assert body["total"] == 4775.0


def test_create_order_returns_line_totals(client: TestClient) -> None:
    body = create_order(client)

    assert [item["line_total"] for item in body["items"]] == [5000.0, 250.0]
    assert body["items"][0]["product_name"] == "Mechanical Keyboard"
    assert body["items"][0]["quantity"] == 2


def test_create_order_trims_customer_name(client: TestClient) -> None:
    body = create_order(client, {**SAMPLE_ORDER, "customer_name": "  Ravi Kumar  "})

    assert body["customer_name"] == "Ravi Kumar"


def test_get_order_by_id(client: TestClient) -> None:
    created = create_order(client)

    response = client.get(f"{ORDERS_URL}/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_order_returns_404(client: TestClient) -> None:
    response = client.get(f"{ORDERS_URL}/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order 9999 not found"


def test_list_orders_returns_all_orders(client: TestClient) -> None:
    create_order(client)
    create_order(client, {**SAMPLE_ORDER, "customer_name": "Second Customer"})

    response = client.get(ORDERS_URL)

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert [order["customer_name"] for order in body] == ["Asha Verma", "Second Customer"]


def test_list_orders_is_empty_initially(client: TestClient) -> None:
    response = client.get(ORDERS_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_list_orders_supports_pagination(client: TestClient) -> None:
    for index in range(3):
        create_order(client, {**SAMPLE_ORDER, "customer_name": f"Customer {index}"})

    response = client.get(ORDERS_URL, params={"skip": 1, "limit": 1})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["customer_name"] == "Customer 1"


def test_list_orders_filters_by_status(client: TestClient) -> None:
    first = create_order(client)
    create_order(client, {**SAMPLE_ORDER, "customer_name": "Second Customer"})
    client.patch(f"{ORDERS_URL}/{first['id']}/status", json={"status": "CONFIRMED"})

    response = client.get(ORDERS_URL, params={"status": "CONFIRMED"})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == first["id"]


def test_update_order_status(client: TestClient) -> None:
    created = create_order(client)

    response = client.patch(
        f"{ORDERS_URL}/{created['id']}/status", json={"status": "CONFIRMED"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CONFIRMED"


def test_update_status_on_missing_order_returns_404(client: TestClient) -> None:
    response = client.patch(f"{ORDERS_URL}/404/status", json={"status": "CONFIRMED"})

    assert response.status_code == 404


def test_update_status_rejects_invalid_transition(client: TestClient) -> None:
    created = create_order(client)

    response = client.patch(
        f"{ORDERS_URL}/{created['id']}/status", json={"status": "SHIPPED"}
    )

    assert response.status_code == 409
    assert "PENDING" in response.json()["detail"]
    assert "SHIPPED" in response.json()["detail"]


def test_order_can_move_through_full_lifecycle(client: TestClient) -> None:
    created = create_order(client)
    order_id = created["id"]

    for new_status in ["CONFIRMED", "SHIPPED", "DELIVERED"]:
        response = client.patch(
            f"{ORDERS_URL}/{order_id}/status", json={"status": new_status}
        )
        assert response.status_code == 200
        assert response.json()["status"] == new_status

    response = client.patch(f"{ORDERS_URL}/{order_id}/status", json={"status": "CANCELLED"})
    assert response.status_code == 409


def test_delivered_order_cannot_change_status(client: TestClient) -> None:
    created = create_order(client)
    order_id = created["id"]
    for new_status in ["CONFIRMED", "SHIPPED", "DELIVERED"]:
        client.patch(f"{ORDERS_URL}/{order_id}/status", json={"status": new_status})

    response = client.patch(f"{ORDERS_URL}/{order_id}/status", json={"status": "PENDING"})

    assert response.status_code == 409


def test_add_multiple_items_recalculates_totals(client: TestClient) -> None:
    created = create_order(client)

    response = client.post(
        f"{ORDERS_URL}/{created['id']}/items",
        json={
            "items": [
                {"product_name": "USB-C Cable", "unit_price": 499.00, "quantity": 2},
                {"product_name": "Laptop Stand", "unit_price": 1500.50, "quantity": 1},
            ]
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert len(body["items"]) == 4
    assert body["subtotal"] == 7748.50
    assert body["discount"] == 774.85
    assert body["total"] == 7023.65


def test_order_totals_do_not_discount_shipping(client: TestClient) -> None:
    body = create_order(
        client,
        {
            "customer_name": "Rounding Check",
            "items": [
                {"product_name": "Single Item", "unit_price": 999.99, "quantity": 1}
            ],
        },
    )

    assert body["subtotal"] == 999.99
    assert body["discount"] == 100.00
    assert body["shipping"] == 50.00
    assert body["total"] == 949.99


def test_add_items_to_missing_order_returns_404(client: TestClient) -> None:
    response = client.post(
        f"{ORDERS_URL}/999/items",
        json={"items": [{"product_name": "Cable", "unit_price": 10, "quantity": 1}]},
    )

    assert response.status_code == 404


def test_add_items_to_confirmed_order_returns_409(client: TestClient) -> None:
    created = create_order(client)
    order_id = created["id"]
    client.patch(f"{ORDERS_URL}/{order_id}/status", json={"status": "CONFIRMED"})

    response = client.post(
        f"{ORDERS_URL}/{order_id}/items",
        json={"items": [{"product_name": "Cable", "unit_price": 10, "quantity": 1}]},
    )

    assert response.status_code == 409
    assert "PENDING" in response.json()["detail"]


def test_cancelled_order_rejects_further_changes(client: TestClient) -> None:
    created = create_order(client)
    order_id = created["id"]
    client.patch(f"{ORDERS_URL}/{order_id}/status", json={"status": "CANCELLED"})

    status_response = client.patch(
        f"{ORDERS_URL}/{order_id}/status", json={"status": "CONFIRMED"}
    )
    items_response = client.post(
        f"{ORDERS_URL}/{order_id}/items",
        json={"items": [{"product_name": "Cable", "unit_price": 10, "quantity": 1}]},
    )

    assert status_response.status_code == 409
    assert items_response.status_code == 409


def test_openapi_schema_exposes_all_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/orders" in paths
    assert "/api/v1/orders/{order_id}" in paths
    assert "/api/v1/orders/{order_id}/status" in paths
    assert "/api/v1/orders/{order_id}/items" in paths


@pytest.mark.parametrize("order_id", ["abc", 0, -5])
def test_invalid_order_id_path_is_rejected(client: TestClient, order_id: Any) -> None:
    response = client.get(f"{ORDERS_URL}/{order_id}")

    assert response.status_code == 422

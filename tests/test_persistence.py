"""Database persistence tests using a real SQLite file."""

from collections.abc import Generator
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.enums import OrderStatus
from app.main import app
from app.models import Order, OrderItem
from app.schemas import ItemsCreate, OrderCreate, OrderItemCreate
from app.services import order_service


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "orders_test.db"


def make_engine(db_path: Path) -> Engine:
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def file_session_factory(db_path: Path) -> Generator[sessionmaker[Session], None, None]:
    engine = make_engine(db_path)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


def build_order(customer: str = "Persisted Customer") -> OrderCreate:
    return OrderCreate(
        customer_name=customer,
        items=[
            OrderItemCreate(
                product_name="Wireless Mouse", unit_price=Decimal("19.99"), quantity=3
            ),
            OrderItemCreate(
                product_name="Desk Lamp", unit_price=Decimal("125.50"), quantity=1
            ),
        ],
    )


def test_order_and_items_are_written_to_the_sqlite_file(
    file_session_factory: sessionmaker[Session], db_path: Path
) -> None:
    with file_session_factory() as session:
        order = order_service.create_order(session, build_order())
        order_id = order.id

    assert db_path.exists()

    with file_session_factory() as session:
        stored = session.get(Order, order_id)

        assert stored is not None
        assert stored.customer_name == "Persisted Customer"
        assert stored.status is OrderStatus.PENDING
        assert [item.product_name for item in stored.items] == ["Wireless Mouse", "Desk Lamp"]
        assert stored.items[0].unit_price == Decimal("19.99")
        assert stored.items[0].quantity == 3
        assert stored.items[0].line_total == Decimal("59.97")


def test_order_survives_a_new_database_connection(db_path: Path) -> None:
    engine = make_engine(db_path)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        order_id = order_service.create_order(session, build_order()).id
    engine.dispose()

    reopened_engine = make_engine(db_path)
    with sessionmaker(bind=reopened_engine, expire_on_commit=False)() as session:
        stored = session.get(Order, order_id)

        assert stored is not None
        assert len(stored.items) == 2
        assert sum(item.quantity for item in stored.items) == 4
    reopened_engine.dispose()


def test_status_update_is_persisted(file_session_factory: sessionmaker[Session]) -> None:
    with file_session_factory() as session:
        order_id = order_service.create_order(session, build_order()).id

    with file_session_factory() as session:
        order_service.update_status(session, order_id, OrderStatus.CONFIRMED)

    with file_session_factory() as session:
        assert session.get(Order, order_id).status is OrderStatus.CONFIRMED


def test_added_items_are_persisted(file_session_factory: sessionmaker[Session]) -> None:
    with file_session_factory() as session:
        order_id = order_service.create_order(session, build_order()).id

    new_items = ItemsCreate(
        items=[
            OrderItemCreate(
                product_name="USB Hub", unit_price=Decimal("799.00"), quantity=2
            )
        ]
    )
    with file_session_factory() as session:
        order_service.add_items(session, order_id, new_items)

    with file_session_factory() as session:
        stored = session.get(Order, order_id)

        assert len(stored.items) == 3
        assert stored.items[-1].product_name == "USB Hub"
        assert stored.items[-1].unit_price == Decimal("799.00")


def test_deleting_an_order_cascades_to_its_items(
    file_session_factory: sessionmaker[Session],
) -> None:
    with file_session_factory() as session:
        order = order_service.create_order(session, build_order())
        order_id = order.id

    with file_session_factory() as session:
        session.delete(session.get(Order, order_id))
        session.commit()

    with file_session_factory() as session:
        assert session.get(Order, order_id) is None
        remaining = session.scalar(select(func.count()).select_from(OrderItem))
        assert remaining == 0


def test_multiple_orders_are_stored_independently(
    file_session_factory: sessionmaker[Session],
) -> None:
    with file_session_factory() as session:
        first_id = order_service.create_order(session, build_order("First")).id
        second_id = order_service.create_order(session, build_order("Second")).id

    with file_session_factory() as session:
        orders = order_service.list_orders(session)

        assert [order.id for order in orders] == [first_id, second_id]
        assert [order.customer_name for order in orders] == ["First", "Second"]


def test_list_orders_respects_pagination_and_status_filter(
    file_session_factory: sessionmaker[Session],
) -> None:
    with file_session_factory() as session:
        first_id = order_service.create_order(session, build_order("First")).id
        order_service.create_order(session, build_order("Second"))
        order_service.update_status(session, first_id, OrderStatus.CONFIRMED)

    with file_session_factory() as session:
        confirmed = order_service.list_orders(session, status=OrderStatus.CONFIRMED)
        page = order_service.list_orders(session, skip=1, limit=1)

        assert [order.id for order in confirmed] == [first_id]
        assert [order.customer_name for order in page] == ["Second"]


def test_api_writes_reach_the_sqlite_file(
    file_session_factory: sessionmaker[Session], db_path: Path
) -> None:
    def override_get_db() -> Generator[Session, None, None]:
        session = file_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/orders",
            json={
                "customer_name": "API Customer",
                "items": [
                    {"product_name": "Headphones", "unit_price": 1499.00, "quantity": 2}
                ],
            },
        )
        assert response.status_code == 201
        order_id = response.json()["id"]
    finally:
        app.dependency_overrides.clear()

    reopened_engine = make_engine(db_path)
    with sessionmaker(bind=reopened_engine, expire_on_commit=False)() as session:
        stored = session.get(Order, order_id)

        assert stored is not None
        assert stored.customer_name == "API Customer"
        assert stored.items[0].product_name == "Headphones"
        assert stored.items[0].unit_price == Decimal("1499.00")
    reopened_engine.dispose()

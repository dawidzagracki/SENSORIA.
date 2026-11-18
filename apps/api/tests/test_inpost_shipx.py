"""InPost ShipX: payloads, label storage, resume after a pending shipment, errors."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr
from sensoria.config import Settings, get_settings
from sensoria.modules.catalog.models import Product, ProductBook
from sensoria.modules.catalog.types import ProductKind
from sensoria.modules.orders import inpost_shipx
from sensoria.modules.orders.inpost_shipx import (
    SENDER_SETTING_KEY,
    SenderSettings,
    build_payload,
    create_inpost_shipment,
    read_label,
)
from sensoria.modules.orders.models import (
    Cart,
    InpostShipment,
    Order,
    OrderItem,
    Shipment,
    ShipmentNotificationJob,
)
from sensoria.shared.app_settings import AppSetting
from sensoria.shared.errors import DomainError
from sensoria.shared.types import VatRate
from sqlalchemy import func, insert, select, text

from . import test_cart
from .test_cart import CartEnvironment

cart_environment = test_cart.cart_environment
__all__ = ["cart_environment"]

SENDER = {
    "company_name": "Sensoria Terapia",
    "email": "sklep@example.test",
    "phone": "600 100 200",
    "street": "ul. Knosały",
    "building_number": "7B/A",
    "city": "Olsztyn",
    "post_code": "10-015",
}
PDF = b"%PDF-1.4 label"


@pytest.fixture(autouse=True)
def uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(get_settings(), "UPLOADS_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture
def shipx(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    configured: Settings = get_settings().model_copy(
        update={
            "INPOST_SHIPX_TOKEN": SecretStr("token"),
            "INPOST_ORGANIZATION_ID": "123",
            "INPOST_SHIPX_URL": "https://shipx.test",
        }
    )
    monkeypatch.setattr(inpost_shipx, "get_settings", lambda: configured)
    monkeypatch.setattr(inpost_shipx, "POLL_DELAY_SECONDS", 0)
    state: dict[str, Any] = {"calls": [], "tracking_after": 2, "polls": 0, "error": None}

    def fake(
        _settings: Settings, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[bytes, str]:
        state["calls"].append((method, path, body))
        if state["error"] is not None:
            raise state["error"]
        if method == "POST":
            return json.dumps({"id": 5550001, "status": "created"}).encode(), "application/json"
        if path.endswith("/label?format=pdf"):
            return PDF, "application/pdf"
        state["polls"] += 1
        number = "620000000000000000000001" if state["polls"] >= state["tracking_after"] else None
        return json.dumps({"id": 5550001, "tracking_number": number}).encode(), "application/json"

    monkeypatch.setattr(inpost_shipx, "_request", fake)
    return state


async def _order(factory: Any, method: str = "parcel_locker", *, sender: bool = True) -> UUID:
    cart_id, product_id, order_id, item_id = (uuid4() for _ in range(4))
    async with factory() as session, session.begin():
        await session.execute(text("SELECT set_config('sensoria.price_write_guard', 'on', true)"))
        await session.execute(
            insert(Product).values(
                id=product_id, kind=ProductKind.BOOK, name="Książka", slug=f"book-{product_id}"
            )
        )
        await session.execute(
            insert(ProductBook).values(
                product_id=product_id,
                stock_quantity=0,
                low_stock_threshold=0,
                weight_grams=400,
                length_mm=210,
                width_mm=148,
                height_mm=25,
            )
        )
        shipping: dict[str, Any] = {
            "method": method,
            "first_name": "Ewa",
            "last_name": "Kowalska",
            "phone": "+48 600 200 300",
            "address": {"street": "ul. Lipowa 5/3", "postal_code": "10-123", "city": "Olsztyn"}
            if method == "courier"
            else None,
        }
        session.add_all(
            [
                Cart(
                    id=cart_id,
                    session_token_hash="a" * 64,
                    expires_at=datetime.now(UTC) + timedelta(days=1),
                    delivery_method=method,
                ),
                Order(
                    id=order_id,
                    cart_id=cart_id,
                    public_number=f"SEN-2026-{order_id.hex[:8].upper()}",
                    idempotency_key_hash="b" * 64,
                    request_hash="c" * 64,
                    email="ewa@example.test",
                    payment_method="blik",
                    status="paid",
                    fulfillment_status="awaiting_fulfillment",
                    invoice_data={"kind": "private"},
                    shipping_data=shipping,
                    delivery_point_snapshot={"code": "OLS01M"}
                    if method == "parcel_locker"
                    else None,
                    calculation_snapshot={"version": 1},
                    amount_due_grosz=5000,
                ),
                OrderItem(
                    id=item_id,
                    order_id=order_id,
                    product_id=product_id,
                    quantity=2,
                    unit_price_snapshot=2500,
                    vat_rate_snapshot=VatRate.RATE_5,
                    item_settlement={"gross_grosz": 5000},
                ),
                AppSetting(
                    key="orders.shipment_tracking.v1",
                    value={
                        "carriers": {
                            "inpost": {
                                "label": "InPost",
                                "template": "https://inpost.pl/sledzenie-przesylek?number={tracking_number}",
                                "host": "inpost.pl",
                            }
                        }
                    },
                    description="test",
                ),
            ]
        )
        if sender:
            session.add(AppSetting(key=SENDER_SETTING_KEY, value=SENDER, description="test"))
    return order_id


def test_locker_payload_uses_target_point_template_and_phone_digits() -> None:
    order = Order(
        email="ewa@example.test",
        public_number="SEN-1",
        shipping_data={
            "method": "parcel_locker",
            "first_name": "Ewa",
            "last_name": "K",
            "phone": "+48 600 200 300",
        },
        delivery_point_snapshot={"code": "OLS01M"},
    )
    book = ProductBook(height_mm=25, weight_grams=400)
    payload, service = build_payload(order, SenderSettings.model_validate(SENDER), [(book, 2)])
    assert service == "inpost_locker_standard"
    assert payload["custom_attributes"]["target_point"] == "OLS01M"
    assert payload["parcels"] == [{"template": "small"}]
    assert payload["receiver"]["phone"] == "600200300"
    assert payload["sender"]["phone"] == "600100200"
    assert payload["reference"] == "SEN-1"


def test_locker_box_grows_with_stack_height_and_courier_gets_dimensions() -> None:
    sender = SenderSettings.model_validate(SENDER)
    order = Order(
        email="e@example.test",
        shipping_data={
            "method": "parcel_locker",
            "first_name": "E",
            "last_name": "K",
            "phone": "600200300",
        },
        delivery_point_snapshot={"code": "OLS01M"},
    )
    assert build_payload(order, sender, [(ProductBook(height_mm=60), 2)])[0]["parcels"] == [
        {"template": "medium"}
    ]
    assert build_payload(order, sender, [(ProductBook(height_mm=100), 3)])[0]["parcels"] == [
        {"template": "large"}
    ]
    courier = Order(
        email="e@example.test",
        shipping_data={
            "method": "courier",
            "first_name": "E",
            "last_name": "K",
            "phone": "600200300",
            "address": {"street": "ul. Lipowa 5/3", "postal_code": "10-123", "city": "Olsztyn"},
        },
    )
    payload, service = build_payload(
        courier, sender, [(ProductBook(weight_grams=400, height_mm=25), 2)]
    )
    assert service == "inpost_courier_standard"
    receiver = payload["receiver"]["address"]
    assert receiver["street"] == "ul. Lipowa" and receiver["building_number"] == "5/3"
    parcel = payload["parcels"][0]
    assert parcel["weight"] == {"amount": "0.80", "unit": "kg"}
    assert parcel["dimensions"]["height"] == "50"


@pytest.mark.asyncio
async def test_creates_shipment_stores_label_ships_order_and_queues_notices(
    cart_environment: CartEnvironment, shipx: dict[str, Any]
) -> None:
    _, factory = cart_environment
    order_id = await _order(factory)
    async with factory() as session:
        record = await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert record.tracking_number == "620000000000000000000001"
    assert record.label_file_id is not None
    create_call = shipx["calls"][0]
    assert create_call[0] == "POST" and create_call[1] == "/v1/organizations/123/shipments"
    async with factory() as session:
        shipment = await session.scalar(select(Shipment).where(Shipment.order_id == order_id))
        order = await session.get(Order, order_id)
        jobs = await session.scalar(select(func.count()).select_from(ShipmentNotificationJob))
        content, name = await read_label(session, order_id)
    assert shipment is not None and shipment.carrier == "InPost"
    assert order is not None and order.fulfillment_status == "shipped"
    assert jobs == 1
    assert content == PDF and name.endswith(".pdf")


@pytest.mark.asyncio
async def test_a_second_call_is_idempotent_and_does_not_create_another_shipment(
    cart_environment: CartEnvironment, shipx: dict[str, Any]
) -> None:
    _, factory = cart_environment
    order_id = await _order(factory)
    async with factory() as session:
        first = await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    posts = sum(1 for call in shipx["calls"] if call[0] == "POST")
    async with factory() as session:
        second = await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert first == second
    assert sum(1 for call in shipx["calls"] if call[0] == "POST") == posts == 1


@pytest.mark.asyncio
async def test_pending_tracking_number_can_be_resumed_without_creating_twice(
    cart_environment: CartEnvironment, shipx: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, factory = cart_environment
    order_id = await _order(factory)
    shipx["tracking_after"] = 10_000
    monkeypatch.setattr(inpost_shipx, "POLL_ATTEMPTS", 2)
    async with factory() as session:
        with pytest.raises(DomainError) as pending:
            await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert pending.value.code == "INPOST_SHIPX_PENDING"
    async with factory() as session:
        kept = await session.scalar(
            select(InpostShipment).where(InpostShipment.order_id == order_id)
        )
        assert kept is not None and kept.tracking_number is None
        assert await session.scalar(select(Shipment).where(Shipment.order_id == order_id)) is None
    shipx["tracking_after"] = 1
    async with factory() as session:
        done = await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert done.tracking_number and sum(1 for c in shipx["calls"] if c[0] == "POST") == 1


@pytest.mark.asyncio
async def test_requires_sender_settings_and_configuration(
    cart_environment: CartEnvironment, shipx: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, factory = cart_environment
    no_sender = await _order(factory, sender=False)
    async with factory() as session:
        with pytest.raises(DomainError) as missing:
            await create_inpost_shipment(session, order_id=no_sender, actor_id=uuid4())
    assert missing.value.code == "SHIPPING_SENDER_MISSING"
    off: Settings = get_settings().model_copy(update={"INPOST_SHIPX_TOKEN": None})
    monkeypatch.setattr(inpost_shipx, "get_settings", lambda: off)
    async with factory() as session:
        with pytest.raises(DomainError) as disabled:
            await create_inpost_shipment(session, order_id=no_sender, actor_id=uuid4())
    assert disabled.value.code == "INPOST_SHIPX_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_provider_errors_are_reported_and_nothing_is_marked_shipped(
    cart_environment: CartEnvironment, shipx: dict[str, Any]
) -> None:
    _, factory = cart_environment
    order_id = await _order(factory)
    shipx["error"] = DomainError("INPOST_SHIPX_REJECTED", "InPost odrzucił dane przesyłki.", 422)
    async with factory() as session:
        with pytest.raises(DomainError) as rejected:
            await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert rejected.value.code == "INPOST_SHIPX_REJECTED"
    async with factory() as session:
        order = await session.get(Order, order_id)
        assert order is not None and order.fulfillment_status == "awaiting_fulfillment"
        assert await session.scalar(select(func.count()).select_from(InpostShipment)) == 0


@pytest.mark.asyncio
async def test_courier_orders_use_the_courier_service(
    cart_environment: CartEnvironment, shipx: dict[str, Any]
) -> None:
    _, factory = cart_environment
    order_id = await _order(factory, "courier")
    async with factory() as session:
        record = await create_inpost_shipment(session, order_id=order_id, actor_id=uuid4())
    assert record.service == "inpost_courier_standard"
    assert shipx["calls"][0][2]["receiver"]["address"]["building_number"] == "5/3"

"""InPost ShipX: create a shipment + label from the admin panel and record it as shipped.

Without ``INPOST_SHIPX_TOKEN``/``INPOST_ORGANIZATION_ID`` the feature is off and staff keep the
manual flow (type the tracking number). The API token never leaves the backend.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request as HttpRequest
from urllib.request import urlopen
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sensoria.config import Settings, get_settings
from sensoria.modules.catalog.models import Product, ProductBook
from sensoria.modules.catalog.types import ProductKind
from sensoria.modules.storage.models import StoredFile
from sensoria.modules.storage.service import StorageService
from sensoria.shared.app_settings import AppSetting
from sensoria.shared.errors import DomainError

from .models import InpostShipment, Order, OrderItem, Shipment
from .shipments import ship_order

SENDER_SETTING_KEY = "shipping.sender.v1"
POLL_ATTEMPTS = 8
POLL_DELAY_SECONDS = 1.5


class SenderSettings(BaseModel):
    """Shipper data printed on the label (owner-editable, not secret)."""

    model_config = ConfigDict(extra="forbid")
    company_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    phone: str = Field(min_length=9, max_length=20)
    street: str = Field(min_length=1, max_length=100)
    building_number: str = Field(min_length=1, max_length=20)
    city: str = Field(min_length=1, max_length=100)
    post_code: str = Field(pattern=r"^\d{2}-\d{3}$")


def shipx_configured(settings: Settings) -> bool:
    return bool(settings.INPOST_SHIPX_TOKEN and settings.INPOST_ORGANIZATION_ID)


def _template_for(books: list[tuple[ProductBook | None, int]]) -> str:
    """Pick the locker box size (A/B/C) from stacked book height; unknown size → small."""
    height = 0
    for book, quantity in books:
        if book is None or not book.height_mm:
            continue
        height += book.height_mm * quantity
    if height <= 80:
        return "small"
    if height <= 190:
        return "medium"
    return "large"


def _split_building(street_line: str) -> tuple[str, str]:
    """Split 'ul. Lipowa 5/3' into street and building number for the courier address."""
    parts = street_line.strip().rsplit(" ", 1)
    if len(parts) == 2 and any(ch.isdigit() for ch in parts[1]):
        return parts[0], parts[1]
    return street_line.strip(), "1"


def _request(
    settings: Settings, method: str, path: str, body: dict[str, Any] | None = None
) -> tuple[bytes, str]:
    assert settings.INPOST_SHIPX_TOKEN
    request = HttpRequest(  # noqa: S310 - endpoint is operator configuration
        f"{settings.INPOST_SHIPX_URL.rstrip('/')}{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {settings.INPOST_SHIPX_TOKEN.get_secret_value()}",
            "Content-Type": "application/json",
            "Accept": "application/json" if not path.endswith("label") else "application/pdf",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:  # noqa: S310
            return response.read(10_000_000), response.headers.get("Content-Type", "")
    except HTTPError as error:
        detail = error.read(2000).decode("utf-8", "replace")
        if error.code in {401, 403}:
            raise DomainError(
                "INPOST_SHIPX_AUTH", "InPost odrzucił klucz API. Sprawdź token i organizację.", 502
            ) from error
        if error.code in {400, 422}:
            raise DomainError(
                "INPOST_SHIPX_REJECTED",
                f"InPost odrzucił dane przesyłki: {detail[:300]}",
                422,
            ) from error
        raise DomainError(
            "INPOST_SHIPX_UNAVAILABLE", "InPost jest chwilowo niedostępny. Spróbuj ponownie.", 503
        ) from error
    except (URLError, TimeoutError, OSError) as error:
        raise DomainError(
            "INPOST_SHIPX_UNAVAILABLE", "Nie można połączyć się z InPost. Spróbuj ponownie.", 503
        ) from error


async def _call_json(
    settings: Settings, method: str, path: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    raw, _ = await asyncio.to_thread(_request, settings, method, path, body)
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise DomainError(
            "INPOST_SHIPX_UNAVAILABLE", "Otrzymano nieprawidłową odpowiedź InPost.", 502
        ) from error
    if not isinstance(value, dict):
        raise DomainError(
            "INPOST_SHIPX_UNAVAILABLE", "Otrzymano nieprawidłową odpowiedź InPost.", 502
        )
    return value


async def load_sender(session: AsyncSession) -> SenderSettings:
    setting = await session.scalar(select(AppSetting).where(AppSetting.key == SENDER_SETTING_KEY))
    try:
        return SenderSettings.model_validate(setting.value if setting else {})
    except ValidationError:
        raise DomainError(
            "SHIPPING_SENDER_MISSING",
            "Uzupełnij dane nadawcy w Ustawieniach (Dane nadawcy przesyłek).",
            409,
        ) from None


def build_payload(
    order: Order, sender: SenderSettings, books: list[tuple[ProductBook | None, int]]
) -> tuple[dict[str, Any], str]:
    shipping = order.shipping_data or {}
    method = shipping.get("method")
    receiver: dict[str, Any] = {
        "first_name": str(shipping.get("first_name") or "Klient")[:100],
        "last_name": str(shipping.get("last_name") or "—")[:100],
        "email": order.email,
        "phone": "".join(ch for ch in str(shipping.get("phone") or "") if ch.isdigit())[-9:],
    }
    payload: dict[str, Any] = {
        "sender": {
            "company_name": sender.company_name,
            "email": sender.email,
            "phone": "".join(ch for ch in sender.phone if ch.isdigit())[-9:],
            "address": {
                "street": sender.street,
                "building_number": sender.building_number,
                "city": sender.city,
                "post_code": sender.post_code,
                "country_code": "PL",
            },
        },
        "reference": (order.public_number or str(order.id))[:100],
    }
    if method == "parcel_locker":
        point = order.delivery_point_snapshot or {}
        code = point.get("code")
        if not isinstance(code, str):
            raise DomainError(
                "SHIPMENT_POINT_MISSING", "Zamówienie nie ma wybranego Paczkomatu.", 409
            )
        payload.update(
            service="inpost_locker_standard",
            receiver=receiver,
            parcels=[{"template": _template_for(books)}],
            custom_attributes={"sending_method": "dispatch_order", "target_point": code},
        )
        return payload, "inpost_locker_standard"
    address = shipping.get("address") or {}
    street, building = _split_building(str(address.get("street") or ""))
    receiver["address"] = {
        "street": street,
        "building_number": building,
        "city": str(address.get("city") or ""),
        "post_code": str(address.get("postal_code") or ""),
        "country_code": "PL",
    }
    weight = 0
    height = 0
    length = 240
    width = 170
    for book, quantity in books:
        weight += (book.weight_grams if book and book.weight_grams else 500) * quantity
        height += (book.height_mm if book and book.height_mm else 20) * quantity
        if book and book.length_mm:
            length = max(length, book.length_mm)
        if book and book.width_mm:
            width = max(width, book.width_mm)
    weight = weight or 500
    height = height or 20
    payload.update(
        service="inpost_courier_standard",
        receiver=receiver,
        parcels=[
            {
                "dimensions": {
                    "length": str(length),
                    "width": str(width),
                    "height": str(max(height, 1)),
                    "unit": "mm",
                },
                "weight": {"amount": f"{max(weight, 100) / 1000:.2f}", "unit": "kg"},
            }
        ],
        custom_attributes={"sending_method": "dispatch_order"},
    )
    return payload, "inpost_courier_standard"


async def _books(session: AsyncSession, order_id: UUID) -> list[tuple[ProductBook | None, int]]:
    rows = (
        await session.execute(
            select(ProductBook, OrderItem.quantity)
            .select_from(OrderItem)
            .join(Product, Product.id == OrderItem.product_id)
            .outerjoin(ProductBook, ProductBook.product_id == Product.id)
            .where(OrderItem.order_id == order_id, Product.kind == ProductKind.BOOK)
        )
    ).all()
    return [(book, int(quantity)) for book, quantity in rows]


async def _poll_tracking(settings: Settings, shipx_id: str) -> str | None:
    for attempt in range(POLL_ATTEMPTS):
        data = await _call_json(settings, "GET", f"/v1/shipments/{shipx_id}")
        number = data.get("tracking_number")
        if isinstance(number, str) and number.strip():
            return number.strip()
        if attempt + 1 < POLL_ATTEMPTS:
            await asyncio.sleep(POLL_DELAY_SECONDS)
    return None


@dataclass(frozen=True, slots=True)
class InpostResult:
    """Plain values (the session is rolled back several times while talking to InPost)."""

    order_id: UUID
    shipx_id: str
    service: str
    tracking_number: str | None
    label_file_id: UUID | None


async def create_inpost_shipment(
    session: AsyncSession, *, order_id: UUID, actor_id: UUID
) -> InpostResult:
    """Create (or resume) the ShipX shipment, store the label and mark the order shipped."""
    settings = get_settings()
    if not shipx_configured(settings):
        raise DomainError(
            "INPOST_SHIPX_NOT_CONFIGURED",
            "Integracja InPost ShipX nie jest skonfigurowana. Wpisz numer ręcznie.",
            409,
        )
    order = await session.get(Order, order_id)
    if order is None:
        raise DomainError("ORDER_NOT_FOUND", "Nie znaleziono zamówienia.", 404)
    shipping = order.shipping_data if isinstance(order.shipping_data, dict) else {}
    if order.status != "paid" or shipping.get("method") not in {"parcel_locker", "courier"}:
        raise DomainError(
            "SHIPMENT_METHOD_INVALID", "To zamówienie nie wymaga nadania przesyłki InPost.", 409
        )
    sender = await load_sender(session)
    books = await _books(session, order_id)
    payload, service = build_payload(order, sender, books)
    order_number = order.public_number or str(order.id)
    existing = await session.scalar(
        select(InpostShipment).where(InpostShipment.order_id == order_id)
    )
    record_id = existing.id if existing else None
    shipx_id = existing.shipx_id if existing else ""
    tracking = existing.tracking_number if existing else None
    label_file_id = existing.label_file_id if existing else None
    await session.rollback()  # release the read transaction before talking to InPost
    if record_id is None:
        created = await _call_json(
            settings,
            "POST",
            f"/v1/organizations/{settings.INPOST_ORGANIZATION_ID}/shipments",
            payload,
        )
        shipx_id = str(created.get("id") or "")
        if not shipx_id:
            raise DomainError(
                "INPOST_SHIPX_UNAVAILABLE", "InPost nie zwrócił numeru przesyłki.", 502
            )
        record = InpostShipment(
            order_id=order_id, shipx_id=shipx_id, service=service, created_by=actor_id
        )
        session.add(record)
        await session.commit()
        record_id = record.id
    tracking = tracking or await _poll_tracking(settings, shipx_id)
    if tracking is None:
        raise DomainError(
            "INPOST_SHIPX_PENDING",
            "InPost jeszcze przetwarza przesyłkę. Spróbuj ponownie za chwilę.",
            503,
        )
    if label_file_id is None:
        label, _ = await asyncio.to_thread(
            _request, settings, "GET", f"/v1/shipments/{shipx_id}/label?format=pdf"
        )
        if not label.startswith(b"%PDF"):
            raise DomainError("INPOST_SHIPX_UNAVAILABLE", "InPost nie zwrócił etykiety PDF.", 502)
        stored = await StorageService().store_file(
            session,
            category="documents",
            scope_id=order_id,
            year=datetime.now(UTC).year,
            content=label,
            original_name=f"etykieta-{order_number}.pdf",
            mime_type="application/pdf",
        )
        row = await session.get(InpostShipment, record_id, with_for_update=True)
        assert row is not None
        row.tracking_number = tracking
        row.label_file_id = label_file_id = stored.id
        await session.commit()
    already = await session.scalar(select(Shipment.id).where(Shipment.order_id == order_id))
    await session.rollback()  # ship_order opens its own transaction
    if already is None:
        await ship_order(
            session,
            order_id=order_id,
            carrier="inpost",
            tracking_number=tracking,
            actor_id=actor_id,
        )
    return InpostResult(
        order_id=order_id,
        shipx_id=shipx_id,
        service=service,
        tracking_number=tracking,
        label_file_id=label_file_id,
    )


async def read_label(session: AsyncSession, order_id: UUID) -> tuple[bytes, str]:
    record = await session.scalar(select(InpostShipment).where(InpostShipment.order_id == order_id))
    if record is None or record.label_file_id is None:
        raise DomainError("LABEL_NOT_FOUND", "Etykieta nie jest jeszcze dostępna.", 404)
    stored = await session.get(StoredFile, record.label_file_id)
    if stored is None:
        raise DomainError("LABEL_NOT_FOUND", "Etykieta nie jest jeszcze dostępna.", 404)
    path = StorageService().resolve_file(stored)
    return await asyncio.to_thread(path.read_bytes), stored.original_name

"""Transactional enqueueing and templates; idempotent by key."""

from __future__ import annotations

import re
import unicodedata
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sensoria.shared.errors import DomainError

from .models import SmsOutbox

_DIGITS = re.compile(r"\D")


def normalize_phone(value: str | None) -> str | None:
    """Return E.164 (+48…) for Polish and explicit international numbers; None if unusable."""
    if not value:
        return None
    raw = value.strip()
    international = raw.startswith("+") or raw.startswith("00")
    digits = _DIGITS.sub("", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    if international:
        pass
    elif len(digits) == 9:
        digits = "48" + digits
    elif len(digits) == 11 and digits.startswith("48"):
        pass
    else:
        return None
    if not 10 <= len(digits) <= 15:
        return None
    if digits.startswith("48") and len(digits) != 11:
        return None
    return "+" + digits


def _plain(text: str) -> str:
    """Strip diacritics so the message stays one cheap GSM-7 segment."""
    folded = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(c for c in folded if not unicodedata.combining(c))


def render_sms(template_key: str, variables: dict[str, Any]) -> str:
    number = variables.get("order_number", "")
    if template_key == "test":
        return "SENSORIA: test SMS - integracja dziala."
    if template_key == "shipment_sent":
        tracking = variables.get("tracking_number") or ""
        carrier = str(variables.get("carrier") or "InPost").upper()
        text = f"SENSORIA: zamowienie {number} nadane ({carrier})."
        if tracking:
            text += f" Numer przesylki: {tracking}."
        return _plain(text)[:300]
    if template_key == "pickup_ready":
        return _plain(f"SENSORIA: zamowienie {number} czeka na odbior w gabinecie.")[:300]
    if template_key == "parcel_locker_ready":
        return _plain(f"SENSORIA: paczka {number} gotowa do odbioru w Paczkomacie.")[:300]
    raise DomainError("SMS_TEMPLATE_UNKNOWN", "Nieznany szablon SMS.", 500)


async def enqueue_sms(
    session: AsyncSession,
    *,
    template_key: str,
    phone: str | None,
    variables: dict[str, Any],
    idempotency_key: str,
    order_id: UUID | None = None,
) -> SmsOutbox | None:
    """Insert into the caller's transaction; None when the number is unusable."""
    recipient = normalize_phone(phone)
    if recipient is None:
        return None
    existing = await session.scalar(
        select(SmsOutbox).where(SmsOutbox.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing
    row = SmsOutbox(
        idempotency_key=idempotency_key,
        template_key=template_key,
        recipient=recipient,
        body=render_sms(template_key, variables),
        order_id=order_id,
    )
    session.add(row)
    await session.flush()
    return row

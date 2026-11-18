"""Transactional SMS: phone normalisation, templates, outbox worker and shipment hook."""

from __future__ import annotations

import pytest
from sensoria.modules.sms.models import SmsOutbox
from sensoria.modules.sms.outbox import enqueue_sms, normalize_phone, render_sms
from sensoria.modules.sms.provider import PermanentSmsError, TransientSmsError
from sensoria.modules.sms.worker import process_sms_outbox
from sqlalchemy import select

from . import test_cart
from .test_cart import CartEnvironment

cart_environment = test_cart.cart_environment
__all__ = ["cart_environment"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("600 100 200", "+48600100200"),
        ("+48 600-100-200", "+48600100200"),
        ("48600100200", "+48600100200"),
        ("0048600100200", "+48600100200"),
        ("+44 7700 900123", "+447700900123"),
        ("12345", None),
        ("", None),
        (None, None),
        ("+48 600 100", None),
    ],
)
def test_phone_numbers_are_normalised_or_rejected(raw: str | None, expected: str | None) -> None:
    assert normalize_phone(raw) == expected


def test_messages_are_plain_ascii_and_short() -> None:
    text = render_sms(
        "shipment_sent",
        {
            "order_number": "SEN-2026-AB",
            "tracking_number": "6200000000000000000001",
            "carrier": "InPost",
        },
    )
    assert text.isascii() and len(text) <= 300
    assert "6200000000000000000001" in text and "SEN-2026-AB" in text
    assert "zamowienie" in render_sms("pickup_ready", {"order_number": "X"})


class FakeProvider:
    def __init__(self, *errors: Exception) -> None:
        self.sent: list[tuple[str, str]] = []
        self.errors = list(errors)

    async def send(self, to: str, text: str) -> str:
        if self.errors:
            raise self.errors.pop(0)
        self.sent.append((to, text))
        return "MSG1"


@pytest.mark.asyncio
async def test_enqueue_is_idempotent_and_ignores_unusable_numbers(
    cart_environment: CartEnvironment,
) -> None:
    _, factory = cart_environment
    async with factory() as session, session.begin():
        first = await enqueue_sms(
            session,
            template_key="pickup_ready",
            phone="600100200",
            variables={"order_number": "A"},
            idempotency_key="k1",
        )
        again = await enqueue_sms(
            session,
            template_key="pickup_ready",
            phone="600100200",
            variables={"order_number": "A"},
            idempotency_key="k1",
        )
        nothing = await enqueue_sms(
            session,
            template_key="pickup_ready",
            phone="abc",
            variables={"order_number": "A"},
            idempotency_key="k2",
        )
    assert first is not None and again is not None and first.id == again.id
    assert nothing is None


@pytest.mark.asyncio
async def test_worker_sends_retries_and_fails_permanently(
    cart_environment: CartEnvironment,
) -> None:
    _, factory = cart_environment
    async with factory() as session, session.begin():
        for key in ("ok", "later", "bad"):
            await enqueue_sms(
                session,
                template_key="pickup_ready",
                phone="600100200",
                variables={"order_number": key},
                idempotency_key=key,
            )
    provider = FakeProvider(TransientSmsError("http_503"), PermanentSmsError("api_13"))
    counts = await process_sms_outbox(factory, provider=provider)
    assert counts["sent"] == 1 and counts["retry"] == 1 and counts["failed"] == 1
    async with factory() as session:
        rows = {r.idempotency_key: r for r in (await session.scalars(select(SmsOutbox))).all()}
    statuses = sorted(r.status for r in rows.values())
    assert statuses == ["failed", "retry", "sent"]
    assert any(r.last_error == "api_13" for r in rows.values())
    assert provider.sent and provider.sent[0][0] == "+48600100200"


@pytest.mark.asyncio
async def test_worker_does_nothing_without_credentials(
    cart_environment: CartEnvironment,
) -> None:
    _, factory = cart_environment
    counts = await process_sms_outbox(factory)
    assert counts["skipped_unconfigured"] == 1 and counts["sent"] == 0

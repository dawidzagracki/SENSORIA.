"""Guest sign-in with a one-time e-mail code."""

from __future__ import annotations

import re
from typing import Any

import pytest
from httpx import AsyncClient
from sensoria.config import Settings, get_settings
from sensoria.modules.accounts.models import Customer, EmailLoginCode
from sensoria.modules.catalog.types import ProductKind
from sensoria.modules.mail.models import MailOutbox
from sqlalchemy import func, select, update

from . import test_cart
from .test_cart import CartEnvironment
from .test_library import _pay, uploads
from .test_payments import _checkout, stripe_settings

cart_environment = test_cart.cart_environment
__all__ = ["cart_environment", "stripe_settings", "uploads"]
HEADERS = {"Origin": "http://localhost"}


async def _csrf(client: AsyncClient) -> dict[str, str]:
    token = (await client.get("/accounts/csrf")).json()["csrf_token"]
    return {**HEADERS, "X-CSRF-Token": token, "Cookie": f"sensoria_csrf={token}"}


def _session_cookie(response: Any) -> str:
    for header in response.headers.get_list("set-cookie"):
        if header.startswith("sensoria_session="):
            return str(header.split(";", 1)[0])
    raise AssertionError("brak ciasteczka sesji")


async def _latest_code(factory: Any, email: str) -> str:
    """The code only exists in the mail body; read it back from the outbox."""
    async with factory() as session:
        row = await session.scalar(
            select(MailOutbox)
            .where(MailOutbox.recipient == email, MailOutbox.template_key == "email_code")
            .order_by(MailOutbox.created_at.desc())
        )
    assert row is not None
    match = re.search(r"\b(\d{6})\b", row.text_body)
    assert match
    return str(match.group(1))


def _audiobook() -> Any:
    from sensoria.modules.catalog.models import ProductAudiobook, ProductAudiobookChapter
    from sensoria.shared.types import VatRate

    from .test_cart import _product

    audio = _product(ProductKind.AUDIOBOOK, price=7900, vat_rate=VatRate.RATE_5)
    audio.audiobook = ProductAudiobook(
        duration_seconds=60,
        narrator="Autorka",
        chapters=[ProductAudiobookChapter(title="Rozdział", length_seconds=60, position=0)],
    )
    return audio


async def _buyer(client: AsyncClient, factory: Any) -> str:
    checkout = await _checkout(client, ProductKind.AUDIOBOOK, factory, product=_audiobook())
    await _pay(client, checkout, factory)
    return "buyer@example.com"


@pytest.mark.asyncio
async def test_unknown_address_gets_the_same_answer_and_no_mail(
    cart_environment: CartEnvironment,
) -> None:
    client, factory = cart_environment
    response = await client.post(
        "/auth/email-code/request", json={"email": "nikt@example.com"}, headers=await _csrf(client)
    )
    assert response.status_code == 200 and "kod" in response.json()["message"]
    async with factory() as session:
        sent = await session.scalar(select(func.count()).select_from(MailOutbox))
    assert sent == 0


@pytest.mark.asyncio
async def test_buyer_signs_in_with_the_code_and_sees_the_purchase(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    email = await _buyer(client, factory)
    client.cookies.clear()
    headers = await _csrf(client)
    assert (
        await client.post("/auth/email-code/request", json={"email": email}, headers=headers)
    ).status_code == 200
    code = await _latest_code(factory, email)
    wrong = await client.post(
        "/auth/email-code/verify",
        json={"email": email, "code": "000000" if code != "000000" else "111111"},
        headers=headers,
    )
    assert wrong.status_code == 400
    ok = await client.post(
        "/auth/email-code/verify", json={"email": email, "code": code}, headers=headers
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["return_to"] == "/konto/biblioteka"
    library = await client.get("/library/mine", headers={"Cookie": _session_cookie(ok)})
    assert library.status_code == 200 and len(library.json()["items"]) == 1
    async with factory() as session:
        customer = await session.scalar(select(Customer).where(Customer.email == email))
    assert customer is not None and customer.email_verified_at is not None
    reuse = await client.post(
        "/auth/email-code/verify", json={"email": email, "code": code}, headers=await _csrf(client)
    )
    assert reuse.status_code == 400  # a code works exactly once


@pytest.mark.asyncio
async def test_code_expires_and_locks_after_too_many_wrong_attempts(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    email = await _buyer(client, factory)
    client.cookies.clear()
    headers = await _csrf(client)
    await client.post("/auth/email-code/request", json={"email": email}, headers=headers)
    code = await _latest_code(factory, email)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert (
            await client.post(
                "/auth/email-code/verify", json={"email": email, "code": wrong}, headers=headers
            )
        ).status_code == 400
    locked = await client.post(
        "/auth/email-code/verify", json={"email": email, "code": code}, headers=headers
    )
    assert locked.status_code == 400  # even the right code is dead after five failures


@pytest.mark.asyncio
async def test_expired_code_is_rejected(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    email = await _buyer(client, factory)
    client.cookies.clear()
    headers = await _csrf(client)
    await client.post("/auth/email-code/request", json={"email": email}, headers=headers)
    code = await _latest_code(factory, email)
    async with factory() as session, session.begin():
        await session.execute(
            update(EmailLoginCode).values(
                expires_at=func.now() - func.make_interval(0, 0, 0, 0, 0, 1)
            )
        )
    gone = await client.post(
        "/auth/email-code/verify", json={"email": email, "code": code}, headers=headers
    )
    assert gone.status_code == 400


@pytest.mark.asyncio
async def test_requests_are_rate_limited_per_address(
    cart_environment: CartEnvironment, stripe_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, factory = cart_environment
    email = await _buyer(client, factory)
    limited: Settings = get_settings().model_copy(update={"EMAIL_CODE_EMAIL_LIMIT": 2})
    from sensoria.modules.accounts import email_code

    monkeypatch.setattr(email_code, "get_settings", lambda: limited)
    client.cookies.clear()
    headers = await _csrf(client)
    statuses = [
        (
            await client.post("/auth/email-code/request", json={"email": email}, headers=headers)
        ).status_code
        for _ in range(3)
    ]
    assert statuses == [200, 200, 429]


@pytest.mark.asyncio
async def test_csrf_is_required(cart_environment: CartEnvironment) -> None:
    client, _ = cart_environment
    response = await client.post(
        "/auth/email-code/request", json={"email": "a@example.com"}, headers=HEADERS
    )
    assert response.status_code == 403

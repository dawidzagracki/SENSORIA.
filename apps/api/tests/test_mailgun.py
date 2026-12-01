"""Mailgun HTTP transport: request shape, provider selection and error classification."""

from __future__ import annotations

import base64
import io
from email.message import Message
from typing import Any
from urllib.error import HTTPError

import pytest
from pydantic import SecretStr
from sensoria.config import Settings, get_settings
from sensoria.modules.mail import transport
from sensoria.modules.mail.transport import (
    MailgunTransport,
    OutgoingMail,
    PermanentMailError,
    SMTPTransport,
    TransientMailError,
    build_transport,
    mail_configured,
)


def _settings(**extra: Any) -> Settings:
    base: dict[str, Any] = {
        "MAILGUN_API_KEY": SecretStr("test-key"),
        "MAILGUN_DOMAIN": "mg.example.test",
        "MAIL_FROM": "SENSORIA <sklep@example.test>",
        "MAIL_REPLY_TO": "kontakt@example.test",
        "SMTP_HOST": None,
    }
    return get_settings().model_copy(update={**base, **extra})


MAIL = OutgoingMail(
    message_id="<1@sensoria.shop.pl>",
    to="klient@example.test",
    subject="Zamówienie żółte",
    html="<p>Cześć</p>",
    text="Cześć",
    attachments=[('voucher"\r\n.pdf', b"%PDF-1.4 x", "application/pdf")],
)


def test_mailgun_wins_over_smtp_and_needs_a_sender() -> None:
    assert isinstance(build_transport(_settings()), MailgunTransport)
    assert isinstance(
        build_transport(_settings(MAILGUN_API_KEY=None, SMTP_HOST="smtp.example.test")),
        SMTPTransport,
    )
    assert mail_configured(_settings())
    assert not mail_configured(_settings(MAIL_FROM=None))
    assert not mail_configured(_settings(MAILGUN_DOMAIN=None))


@pytest.mark.asyncio
async def test_request_carries_fields_attachment_and_basic_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def fake(request: Any, timeout: int) -> io.BytesIO:
        seen.update(url=request.full_url, headers=dict(request.header_items()), body=request.data)
        return io.BytesIO(b'{"id":"x"}')

    monkeypatch.setattr(transport, "urlopen", fake)
    assert await MailgunTransport(_settings()).send(MAIL) == MAIL.message_id
    assert seen["url"] == "https://api.eu.mailgun.net/v3/mg.example.test/messages"
    expected = base64.b64encode(b"api:test-key").decode()
    assert seen["headers"]["Authorization"] == f"Basic {expected}"
    body = seen["body"].decode()
    for fragment in (
        'name="from"\r\n\r\nSENSORIA <sklep@example.test>',
        'name="to"\r\n\r\nklient@example.test',
        "Zamówienie żółte",
        'name="h:Reply-To"',
        'name="o:tracking"\r\n\r\nno',
        'filename="voucher.pdf"',
        "%PDF-1.4 x",
    ):
        assert fragment in body


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (400, PermanentMailError),
        (401, TransientMailError),
        (404, TransientMailError),
        (429, TransientMailError),
        (500, TransientMailError),
    ],
)
@pytest.mark.asyncio
async def test_errors_keep_mail_queued_unless_rejected(
    monkeypatch: pytest.MonkeyPatch, status: int, error: type[Exception]
) -> None:
    def fake(request: Any, timeout: int) -> io.BytesIO:
        raise HTTPError(request.full_url, status, "x", Message(), None)

    monkeypatch.setattr(transport, "urlopen", fake)
    with pytest.raises(error):
        await MailgunTransport(_settings()).send(MAIL)

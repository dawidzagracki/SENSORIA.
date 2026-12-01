"""SMTP transport; works with any relay (Postmark, SES, Resend, own server)."""

from __future__ import annotations

import asyncio
import base64
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4

from sensoria.config import Settings


@dataclass(frozen=True, slots=True)
class OutgoingMail:
    message_id: str
    to: str
    subject: str
    html: str
    text: str
    attachments: list[tuple[str, bytes, str]]


class TransientMailError(Exception):
    """Retryable provider problem (timeout, 4xx)."""


class PermanentMailError(Exception):
    """Rejected message (bad recipient, 5xx); do not retry."""


class MailTransport(Protocol):
    async def send(self, mail: OutgoingMail) -> str: ...


def mailgun_configured(settings: Settings) -> bool:
    return bool(settings.MAILGUN_API_KEY and settings.MAILGUN_DOMAIN)


def mail_configured(settings: Settings) -> bool:
    return bool(settings.MAIL_FROM and (mailgun_configured(settings) or settings.SMTP_HOST))


def mail_provider_detail(settings: Settings) -> str | None:
    if not mail_configured(settings):
        return None
    provider = "Mailgun" if mailgun_configured(settings) else "SMTP"
    return f"{provider}, nadawca {settings.MAIL_FROM}"


def _multipart(
    fields: list[tuple[str, str]], files: list[tuple[str, bytes, str]]
) -> tuple[bytes, str]:
    """Encode a multipart/form-data body (the standard library has no encoder for it)."""
    boundary = f"sensoria-{uuid4().hex}"
    parts: list[bytes] = []
    for name, value in fields:
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
            + value.encode()
            + b"\r\n"
        )
    for filename, content, mime in files:
        safe = filename.replace('"', "").replace("\r", "").replace("\n", "")
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="attachment"; filename="{safe}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
            + content
            + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


class MailgunTransport:
    """Mailgun HTTP API (works with a plain API key, no SMTP credentials needed)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _send_blocking(self, mail: OutgoingMail) -> str:
        s = self.settings
        assert s.MAILGUN_API_KEY and s.MAILGUN_DOMAIN and s.MAIL_FROM
        fields = [
            ("from", s.MAIL_FROM),
            ("to", mail.to),
            ("subject", mail.subject),
            ("text", mail.text),
            ("html", mail.html),
            ("h:Message-Id", mail.message_id),
            # Order links must reach the customer unchanged and untracked.
            ("o:tracking", "no"),
        ]
        if s.MAIL_REPLY_TO:
            fields.append(("h:Reply-To", s.MAIL_REPLY_TO))
        body, content_type = _multipart(fields, mail.attachments)
        token = base64.b64encode(f"api:{s.MAILGUN_API_KEY.get_secret_value()}".encode()).decode()
        request = Request(  # noqa: S310 - base URL is operator configuration
            f"{s.MAILGUN_API_BASE.rstrip('/')}/v3/{quote(s.MAILGUN_DOMAIN)}/messages",
            data=body,
            method="POST",
            headers={"Authorization": f"Basic {token}", "Content-Type": content_type},
        )
        try:
            with urlopen(request, timeout=30) as response:  # noqa: S310
                response.read()
        except HTTPError as error:
            # A wrong key or region (401/403/404) must not discard queued messages.
            if error.code == 400:
                raise PermanentMailError("mailgun_400") from error
            raise TransientMailError(f"mailgun_{error.code}") from error
        except (URLError, TimeoutError, OSError) as error:
            raise TransientMailError(type(error).__name__) from error
        return mail.message_id

    async def send(self, mail: OutgoingMail) -> str:
        return await asyncio.to_thread(self._send_blocking, mail)


def build_transport(settings: Settings) -> MailTransport:
    return MailgunTransport(settings) if mailgun_configured(settings) else SMTPTransport(settings)


class SMTPTransport:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _send_blocking(self, mail: OutgoingMail) -> str:
        s = self.settings
        assert s.SMTP_HOST and s.MAIL_FROM
        message = EmailMessage()
        message["From"] = s.MAIL_FROM
        message["To"] = mail.to
        message["Subject"] = mail.subject
        message["Date"] = formatdate(localtime=False)
        message["Message-ID"] = mail.message_id
        if s.MAIL_REPLY_TO:
            message["Reply-To"] = s.MAIL_REPLY_TO
        message.set_content(mail.text)
        message.add_alternative(mail.html, subtype="html")
        for name, content, mime in mail.attachments:
            main, _, sub = mime.partition("/")
            message.add_attachment(
                content, maintype=main, subtype=sub or "octet-stream", filename=name
            )
        try:
            with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20) as client:
                if s.SMTP_STARTTLS:
                    client.starttls(context=ssl.create_default_context())
                if s.SMTP_USERNAME and s.SMTP_PASSWORD:
                    client.login(s.SMTP_USERNAME, s.SMTP_PASSWORD.get_secret_value())
                client.send_message(message)
        except smtplib.SMTPRecipientsRefused as error:
            raise PermanentMailError("recipient_refused") from error
        except smtplib.SMTPResponseException as error:
            if 500 <= error.smtp_code < 600:
                raise PermanentMailError(f"smtp_{error.smtp_code}") from error
            raise TransientMailError(f"smtp_{error.smtp_code}") from error
        except (OSError, smtplib.SMTPException) as error:
            raise TransientMailError(type(error).__name__) from error
        return mail.message_id

    async def send(self, mail: OutgoingMail) -> str:
        return await asyncio.to_thread(self._send_blocking, mail)


def new_message_id(domain_hint: str = "sensoria.shop.pl") -> str:
    return make_msgid(domain=domain_hint)

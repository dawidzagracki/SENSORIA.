"""Integration status for the owner: what is configured and test sends (no secrets exposed)."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from sensoria.config import get_settings
from sensoria.modules.mail.models import MailOutbox
from sensoria.modules.mail.outbox import enqueue_mail
from sensoria.modules.mail.transport import mail_configured
from sensoria.modules.orders.inpost_shipx import shipx_configured
from sensoria.modules.sms.models import SmsOutbox
from sensoria.modules.sms.outbox import enqueue_sms, normalize_phone
from sensoria.modules.sms.provider import sms_configured
from sensoria.shared.audit_log import ActorType, AuditLog
from sensoria.shared.errors import DomainError

from .common import Owner, SessionDependency

router = APIRouter(prefix="/integrations", tags=["admin-integrations"])


class TestMail(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: str = Field(min_length=5, max_length=320, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class TestSms(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phone: str = Field(min_length=9, max_length=20)


def _stripe_mode(key: str | None) -> str | None:
    if not key:
        return None
    return "live" if key.startswith("sk_live") else "test"


@router.get("")
async def integration_status(session: SessionDependency, _admin: Owner) -> dict[str, Any]:
    s = get_settings()
    stripe_key = s.STRIPE_SECRET_KEY.get_secret_value() if s.STRIPE_SECRET_KEY else None
    failed_mail = int(
        await session.scalar(
            select(func.count()).select_from(MailOutbox).where(MailOutbox.status == "failed")
        )
        or 0
    )
    failed_sms = int(
        await session.scalar(
            select(func.count()).select_from(SmsOutbox).where(SmsOutbox.status == "failed")
        )
        or 0
    )
    site = s.SITE_URL or ""
    return {
        "items": [
            {
                "key": "stripe",
                "name": "Płatności Stripe",
                "configured": bool(stripe_key and s.STRIPE_WEBHOOK_SECRET),
                "detail": f"tryb {_stripe_mode(stripe_key)}" if stripe_key else None,
                "env": ["STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"],
                "help": (
                    "Klucze z panelu Stripe. Webhook: "
                    f"{site or 'https://<domena>'}/api/payments/webhooks/stripe "
                    "(checkout.session.completed, async_payment_succeeded, async_payment_failed, "
                    "expired)."
                ),
            },
            {
                "key": "smtp",
                "name": "Poczta e-mail (SMTP)",
                "configured": mail_configured(s),
                "detail": f"nadawca {s.MAIL_FROM}" if s.MAIL_FROM else None,
                "env": ["SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "MAIL_FROM"],
                "help": (
                    "Dane dostawcy poczty (Postmark, SES, Resend). Do czasu konfiguracji "
                    f"wiadomości czekają w kolejce (nieudane: {failed_mail})."
                ),
            },
            {
                "key": "sms",
                "name": "SMS (SMSAPI.pl)",
                "configured": sms_configured(s),
                "detail": f"nadawca {s.SMS_SENDER}" if s.SMS_SENDER else None,
                "env": ["SMS_API_TOKEN", "SMS_SENDER"],
                "help": (
                    "Token OAuth z panelu SMSAPI i zatwierdzona nazwa nadawcy (do 11 znaków). "
                    f"Nieudane: {failed_sms}."
                ),
            },
            {
                "key": "inpost_points",
                "name": "InPost — mapa punktów",
                "configured": bool(s.INPOST_POINTS_API_URL),
                "detail": "publiczne API punktów (bez klucza)",
                "env": ["INPOST_POINTS_API_URL"],
                "help": "Działa bez klucza. Adres można zmienić tylko dla środowiska testowego.",
            },
            {
                "key": "inpost_shipx",
                "name": "InPost — nadawanie przesyłek (ShipX)",
                "configured": shipx_configured(s),
                "detail": f"organizacja {s.INPOST_ORGANIZATION_ID}"
                if s.INPOST_ORGANIZATION_ID
                else None,
                "env": ["INPOST_SHIPX_TOKEN", "INPOST_ORGANIZATION_ID"],
                "help": (
                    "Token i identyfikator organizacji z Managera Paczek. Uzupełnij też "
                    "Ustawienia → Dane nadawcy przesyłek. Bez tego numer wpisujesz ręcznie."
                ),
            },
            {
                "key": "google",
                "name": "Logowanie przez Google",
                "configured": bool(s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET),
                "detail": None,
                "env": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
                "help": f"Redirect URI w Google Cloud: {site or 'https://<domena>'}/api/auth/google/callback.",
            },
            {
                "key": "site",
                "name": "Adres publiczny (HTTPS)",
                "configured": site.startswith("https://"),
                "detail": site or None,
                "env": ["SITE_URL", "NEXT_PUBLIC_API_URL", "DOMAIN"],
                "help": "Na produkcji wymagany jest HTTPS (certyfikat Let's Encrypt przez Caddy).",
            },
        ]
    }


@router.post("/test-mail")
async def send_test_mail(
    payload: TestMail, session: SessionDependency, admin: Owner
) -> dict[str, Any]:
    async with session.begin():
        await enqueue_mail(
            session,
            template_key="ops_alert",
            recipient=payload.to,
            variables={
                "title": "Test poczty SENSORIA",
                "lines": ["Jeśli to czytasz, poczta sklepu działa poprawnie."],
                "link": None,
            },
            idempotency_key=f"test-mail:{secrets.token_hex(8)}",
        )
        session.add(
            AuditLog(
                actor_type=ActorType.ADMINISTRATOR,
                actor_id=admin.id,
                entity_type="integration",
                entity_id=admin.id,
                action="integration.test_mail",
                payload={},
            )
        )
    return {
        "queued": True,
        "configured": mail_configured(get_settings()),
        "message": "Wiadomość testowa trafiła do kolejki (wysyłka w ciągu kilkunastu sekund).",
    }


@router.post("/test-sms")
async def send_test_sms(
    payload: TestSms, session: SessionDependency, admin: Owner
) -> dict[str, Any]:
    if normalize_phone(payload.phone) is None:
        raise DomainError("SMS_PHONE_INVALID", "Podaj prawidłowy numer telefonu.", 422)
    async with session.begin():
        await enqueue_sms(
            session,
            template_key="test",
            phone=payload.phone,
            variables={},
            idempotency_key=f"test-sms:{secrets.token_hex(8)}",
        )
        session.add(
            AuditLog(
                actor_type=ActorType.ADMINISTRATOR,
                actor_id=admin.id,
                entity_type="integration",
                entity_id=admin.id,
                action="integration.test_sms",
                payload={},
            )
        )
    return {
        "queued": True,
        "configured": sms_configured(get_settings()),
        "message": "SMS testowy trafił do kolejki.",
    }

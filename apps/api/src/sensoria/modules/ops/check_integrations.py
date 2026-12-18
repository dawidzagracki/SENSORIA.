"""Verify configured credentials against the real providers without printing any secret.

Run inside the API container: ``python -m sensoria.modules.ops.check_integrations``.
Only read-only requests are made; nothing is charged or sent.
"""

from __future__ import annotations

import base64
import json
import smtplib
import ssl
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from sensoria.config import Settings, get_settings

MAILGUN_REGIONS = ("https://api.eu.mailgun.net", "https://api.mailgun.net")


def _get(url: str, authorization: str) -> tuple[int, dict[str, Any]]:
    """Return (HTTP status, JSON body); status 0 means the provider was not reached."""
    request = Request(url, headers={"Authorization": authorization})  # noqa: S310
    try:
        with urlopen(request, timeout=20) as response:  # noqa: S310
            body = json.loads(response.read(200_000) or b"{}")
            return response.status, body if isinstance(body, dict) else {}
    except HTTPError as error:
        return error.code, {}
    except (URLError, TimeoutError, OSError, ValueError):
        return 0, {}


def check_stripe(s: Settings) -> tuple[str, str]:
    if not s.STRIPE_SECRET_KEY:
        return "BRAK", "brak STRIPE_SECRET_KEY"
    key = s.STRIPE_SECRET_KEY.get_secret_value()
    status, _ = _get(f"{s.STRIPE_API_BASE.rstrip('/')}/v1/balance", f"Bearer {key}")
    if status != 200:
        return "BŁĄD", f"Stripe odrzucił klucz (HTTP {status})"
    mode = "PRODUKCYJNY" if key.startswith(("sk_live", "rk_live")) else "testowy"
    if not s.STRIPE_WEBHOOK_SECRET:
        return "BŁĄD", f"klucz {mode} działa, ale brakuje STRIPE_WEBHOOK_SECRET"
    if not s.STRIPE_WEBHOOK_SECRET.get_secret_value().startswith("whsec_"):
        return "BŁĄD", "sekret webhooka powinien zaczynać się od whsec_"
    return "OK", f"klucz {mode} działa; webhook sprawdzi dopiero testowa płatność"


def check_mailgun(s: Settings) -> tuple[str, str]:
    if not (s.MAILGUN_API_KEY and s.MAILGUN_DOMAIN):
        return "BRAK", "brak MAILGUN_API_KEY lub MAILGUN_DOMAIN"
    token = base64.b64encode(f"api:{s.MAILGUN_API_KEY.get_secret_value()}".encode()).decode()
    statuses: list[int] = []
    for region in (s.MAILGUN_API_BASE, *MAILGUN_REGIONS):
        status, body = _get(f"{region}/v4/domains/{quote(s.MAILGUN_DOMAIN)}", f"Basic {token}")
        statuses.append(status)
        if status == 200:
            domain = body.get("domain")
            state = domain.get("state") if isinstance(domain, dict) else None
            if region != s.MAILGUN_API_BASE:
                return "BŁĄD", f"domena jest w innym regionie — ustaw MAILGUN_API_BASE={region}"
            if state not in (None, "active"):
                return "BŁĄD", f"domena w Mailgun ma stan '{state}' — dokończ wpisy DNS"
            if not s.MAIL_FROM:
                return "BŁĄD", "klucz działa, ale brakuje MAIL_FROM"
            return "OK", "klucz i domena działają; wyślij jeszcze e-mail testowy z panelu"
    return (
        "UWAGA",
        f"nie można odczytać domeny (HTTP {statuses}). Klucz „tylko do wysyłki” tak się "
        "zachowuje — rozstrzygnie e-mail testowy z panelu → Integracje",
    )


def check_smtp(s: Settings) -> tuple[str, str]:
    """Log in to the SMTP relay (e.g. Brevo) without sending anything."""
    if not s.SMTP_HOST:
        return "BRAK", "brak SMTP_HOST — e-maile czekają w kolejce"
    if not s.MAIL_FROM:
        return "BŁĄD", "brakuje MAIL_FROM"
    try:
        with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20) as client:
            if s.SMTP_STARTTLS:
                client.starttls(context=ssl.create_default_context())
            if s.SMTP_USERNAME and s.SMTP_PASSWORD:
                client.login(s.SMTP_USERNAME, s.SMTP_PASSWORD.get_secret_value())
    except smtplib.SMTPAuthenticationError:
        return "BŁĄD", "serwer SMTP odrzucił login lub klucz"
    except (smtplib.SMTPException, OSError) as error:
        return "BŁĄD", f"brak połączenia z SMTP ({type(error).__name__})"
    return "OK", "logowanie do SMTP działa; wyślij jeszcze e-mail testowy z panelu"


def check_mail(s: Settings) -> tuple[str, str]:
    """Mailgun is used when its key and domain are set; otherwise SMTP."""
    if s.MAILGUN_API_KEY and s.MAILGUN_DOMAIN:
        status, detail = check_mailgun(s)
        return status, f"Mailgun — {detail}"
    status, detail = check_smtp(s)
    return status, f"SMTP {s.SMTP_HOST or ''} — {detail}"


def check_google(s: Settings) -> tuple[str, str]:
    if not (s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET):
        return "BRAK", "logowanie przez Google wyłączone"
    if not s.GOOGLE_CLIENT_ID.endswith(".apps.googleusercontent.com"):
        return "BŁĄD", "Client ID powinien kończyć się na .apps.googleusercontent.com"
    redirect = f"{(s.SITE_URL or '').rstrip('/')}/api/auth/google/callback"
    return "OK", f"wartości wpisane; w Google musi być redirect URI: {redirect}"


def check_inpost(s: Settings) -> tuple[str, str]:
    if not (s.INPOST_SHIPX_TOKEN and s.INPOST_ORGANIZATION_ID):
        return "BRAK", "numery przesyłek wpisywane ręcznie"
    status, _ = _get(
        f"{s.INPOST_SHIPX_URL.rstrip('/')}/v1/organizations/{quote(s.INPOST_ORGANIZATION_ID)}",
        f"Bearer {s.INPOST_SHIPX_TOKEN.get_secret_value()}",
    )
    return ("OK", "token działa") if status == 200 else ("BŁĄD", f"InPost: HTTP {status}")


def main() -> int:
    settings = get_settings()
    failed = False
    for name, check in (
        ("Stripe", check_stripe),
        ("Poczta", check_mail),
        ("Google", check_google),
        ("InPost ShipX", check_inpost),
    ):
        status, detail = check(settings)
        failed = failed or status == "BŁĄD"
        print(f"[{status:^5}] {name}: {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

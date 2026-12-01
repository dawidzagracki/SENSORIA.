"""The credential checker reports problems and never echoes secrets."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import SecretStr
from sensoria.config import Settings, get_settings
from sensoria.modules.ops import check_integrations as checker

SECRET = "sk_live_do-not-print"


def _settings(**extra: Any) -> Settings:
    base: dict[str, Any] = {
        "STRIPE_SECRET_KEY": SecretStr(SECRET),
        "STRIPE_WEBHOOK_SECRET": SecretStr("whsec_hidden"),
        "MAILGUN_API_KEY": SecretStr("mg-hidden"),
        "MAILGUN_DOMAIN": "mg.example.test",
        "MAILGUN_API_BASE": "https://api.eu.mailgun.net",
        "MAIL_FROM": "a@example.test",
        "GOOGLE_CLIENT_ID": None,
        "GOOGLE_CLIENT_SECRET": None,
        "INPOST_SHIPX_TOKEN": None,
        "INPOST_ORGANIZATION_ID": None,
    }
    return get_settings().model_copy(update={**base, **extra})


def test_report_shows_live_mode_without_secrets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(checker, "get_settings", _settings)
    monkeypatch.setattr(checker, "_get", lambda *a: (200, {"domain": {"state": "active"}}))
    assert checker.main() == 0
    output = capsys.readouterr().out
    assert "PRODUKCYJNY" in output
    for secret in (SECRET, "whsec_hidden", "mg-hidden"):
        assert secret not in output


def test_rejected_key_and_wrong_region_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checker, "_get", lambda *a: (401, {}))
    assert checker.check_stripe(_settings())[0] == "BŁĄD"
    monkeypatch.setattr(
        checker,
        "_get",
        lambda url, auth: (200, {}) if url.startswith("https://api.mailgun.net") else (404, {}),
    )
    status, detail = checker.check_mailgun(_settings())
    assert status == "BŁĄD" and "MAILGUN_API_BASE=https://api.mailgun.net" in detail

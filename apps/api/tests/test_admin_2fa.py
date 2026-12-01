"""Administrator two-factor authentication: enrolment, login step, replay, recovery, enforcement."""

from __future__ import annotations

import base64
import time
from typing import Any

import pytest
from httpx import AsyncClient
from sensoria.config import Settings, get_settings
from sensoria.modules.admin import auth as admin_auth
from sensoria.modules.admin.models import AdminRecoveryCode, AdminSession, AdminUser
from sensoria.modules.admin.totp import (
    code_at,
    read_challenge,
    sign_challenge,
    verify_code,
)
from sqlalchemy import func, select

from . import test_admin_auth, test_cart
from .test_admin_auth import ORIGIN, PASSWORD, _cookie, _login
from .test_cart import CartEnvironment

cart_environment = test_cart.cart_environment
admin_env = test_admin_auth.admin_env
__all__ = ["admin_env", "cart_environment"]

# RFC 6238 appendix B uses the ASCII secret "12345678901234567890".
RFC_SECRET = base64.b32encode(b"12345678901234567890").decode().rstrip("=")


@pytest.mark.parametrize(
    ("moment", "expected"),
    [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")],
)
def test_codes_match_the_rfc_vectors(moment: int, expected: str) -> None:
    assert code_at(RFC_SECRET, moment // 30) == expected


def test_verification_allows_small_drift_and_rejects_replay() -> None:
    now = 1_700_000_010.0
    step = int(now // 30)
    assert verify_code(RFC_SECRET, code_at(RFC_SECRET, step - 1), None, now) == step - 1
    assert verify_code(RFC_SECRET, code_at(RFC_SECRET, step - 2), None, now) is None
    assert verify_code(RFC_SECRET, code_at(RFC_SECRET, step), step, now) is None
    assert verify_code(RFC_SECRET, "abcdef", None, now) is None


def test_challenge_is_signed_and_expires() -> None:
    from uuid import uuid4

    admin_id = uuid4()
    token = sign_challenge(admin_id, now=1000)
    assert read_challenge(token, now=1100) == admin_id
    assert read_challenge(token, now=1000 + 301) is None
    assert read_challenge(token[:-1] + ("0" if token[-1] != "0" else "1"), now=1100) is None


async def _headers(client: AsyncClient, email: str = "wlascicielka@example.com") -> dict[str, str]:
    body = await _login(client, email)
    cookie = _cookie(client)
    client.cookies.clear()
    return {**ORIGIN, "Cookie": cookie, "X-CSRF-Token": body["csrf_token"]}


async def _enrol(client: AsyncClient) -> tuple[str, list[str], dict[str, str]]:
    headers = await _headers(client)
    setup = await client.post("/admin/auth/2fa/setup", headers=headers)
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]
    assert setup.json()["qr_svg"].lstrip().startswith("<")
    wrong = await client.post("/admin/auth/2fa/enable", headers=headers, json={"code": "000000"})
    assert wrong.status_code in {200, 422}
    step = int(time.time() // 30) - 1  # leave the current step unused for the next login
    enabled = await client.post(
        "/admin/auth/2fa/enable", headers=headers, json={"code": code_at(secret, step)}
    )
    assert enabled.status_code == 200, enabled.text
    return secret, enabled.json()["recovery_codes"], headers


async def _password_step(client: AsyncClient) -> dict[str, Any]:
    client.cookies.clear()
    response = await client.post(
        "/admin/auth/login", json={"email": "wlascicielka@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


@pytest.mark.asyncio
async def test_enrolled_admin_needs_the_second_factor_and_codes_work_once(
    admin_env: CartEnvironment,
) -> None:
    client, factory = admin_env
    secret, recovery, _ = await _enrol(client)
    assert len(recovery) == 10 and len(set(recovery)) == 10
    async with factory() as session:
        user = await session.scalar(
            select(AdminUser).where(AdminUser.email == "wlascicielka@example.com")
        )
        assert user is not None and user.totp_secret_enc and secret not in user.totp_secret_enc
        stored = (await session.scalars(select(AdminRecoveryCode.code_hash))).all()
        assert not set(stored) & set(recovery)
        sessions_before = await session.scalar(select(func.count()).select_from(AdminSession))

    first = await _password_step(client)
    assert first["mfa_required"] is True and "csrf_token" not in first
    assert not client.cookies.get("sensoria_admin_session")
    async with factory() as session:
        assert (
            await session.scalar(select(func.count()).select_from(AdminSession)) == sessions_before
        )

    code = code_at(secret, int(time.time() // 30))
    ok = await client.post(
        "/admin/auth/login/mfa", json={"challenge": first["challenge"], "code": code}
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["csrf_token"]

    second = await _password_step(client)
    replay = await client.post(
        "/admin/auth/login/mfa", json={"challenge": second["challenge"], "code": code}
    )
    assert replay.status_code == 401

    used = await client.post(
        "/admin/auth/login/mfa", json={"challenge": second["challenge"], "code": recovery[0]}
    )
    assert used.status_code == 200, used.text
    third = await _password_step(client)
    again = await client.post(
        "/admin/auth/login/mfa", json={"challenge": third["challenge"], "code": recovery[0]}
    )
    assert again.status_code == 401


@pytest.mark.asyncio
async def test_wrong_second_factor_locks_the_account(admin_env: CartEnvironment) -> None:
    client, _ = admin_env
    await _enrol(client)
    first = await _password_step(client)
    statuses = [
        (
            await client.post(
                "/admin/auth/login/mfa",
                json={"challenge": first["challenge"], "code": "zzzzz-zzzzz"},
            )
        ).status_code
        for _ in range(admin_auth.MAX_FAILED + 1)
    ]
    assert statuses[0] == 401 and statuses[-1] == 429


@pytest.mark.asyncio
async def test_required_2fa_blocks_the_panel_until_enrolled(
    admin_env: CartEnvironment, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = admin_env
    required: Settings = get_settings().model_copy(update={"ADMIN_REQUIRE_2FA": True})
    monkeypatch.setattr(admin_auth, "get_settings", lambda: required)
    headers = await _headers(client)
    blocked = await client.get("/admin/dashboard", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "ADMIN_2FA_SETUP_REQUIRED"
    # Session info and enrolment stay reachable, otherwise nobody could ever enrol.
    headers = await _headers(client)
    assert (await client.post("/admin/auth/2fa/setup", headers=headers)).status_code == 200
    info = await client.get("/admin/auth/session", headers=headers)
    assert info.status_code == 200 and info.json()["mfa"]["enabled"] is False

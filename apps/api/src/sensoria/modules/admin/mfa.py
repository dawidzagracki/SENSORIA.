"""Two-factor enrollment for administrators: setup, enable, disable, recovery codes."""

from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from typing import Any

import qrcode
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi.concurrency import run_in_threadpool
from qrcode.constants import ERROR_CORRECT_M
from qrcode.image.svg import SvgPathImage
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sensoria.config import get_settings
from sensoria.modules.accounts.auth import digest_secret
from sensoria.shared.audit_log import ActorType, AuditLog
from sensoria.shared.errors import DomainError

from .auth import NO_STORE, AdminPrincipal, check_second_factor, hasher
from .models import AdminRecoveryCode, AdminSession, AdminUser
from .totp import (
    decrypt_secret,
    encrypt_secret,
    generate_recovery_codes,
    new_secret,
    provisioning_uri,
    verify_code,
)

INVALID_CODE = "Nieprawidłowy kod weryfikacyjny."


def qr_svg(data: str) -> str:
    qr = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M, box_size=8, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(image_factory=SvgPathImage).save(buffer)
    return buffer.getvalue().decode("utf-8")


def _audit(user: AdminUser, action: str) -> AuditLog:
    return AuditLog(
        actor_type=ActorType.ADMINISTRATOR,
        actor_id=user.id,
        entity_type="admin_user",
        entity_id=user.id,
        action=action,
        payload={},
    )


async def _locked_user(session: AsyncSession, principal: AdminPrincipal) -> AdminUser:
    user = await session.scalar(
        select(AdminUser).where(AdminUser.id == principal.id).with_for_update()
    )
    assert user is not None
    return user


async def _store_recovery_codes(session: AsyncSession, user: AdminUser) -> list[str]:
    codes = generate_recovery_codes()
    await session.execute(delete(AdminRecoveryCode).where(AdminRecoveryCode.admin_id == user.id))
    session.add_all(
        AdminRecoveryCode(admin_id=user.id, code_hash=digest_secret("admin-recovery:" + code))
        for code in codes
    )
    return codes


async def begin_setup(session: AsyncSession, principal: AdminPrincipal) -> dict[str, Any]:
    """Create a pending secret; 2FA stays off until `enable_two_factor` proves a code."""
    user = await _locked_user(session, principal)
    if user.totp_enabled_at is not None:
        raise DomainError(
            "ADMIN_2FA_ALREADY_ENABLED", "Uwierzytelnianie dwuskładnikowe jest już włączone.", 409
        )
    secret = new_secret()
    user.totp_secret_enc = encrypt_secret(secret)
    user.totp_last_step = None
    await session.commit()
    uri = provisioning_uri(secret, user.email)
    return {"secret": secret, "otpauth_uri": uri, "qr_svg": qr_svg(uri)}


async def enable_two_factor(
    session: AsyncSession, principal: AdminPrincipal, code: str
) -> list[str]:
    user = await _locked_user(session, principal)
    if user.totp_enabled_at is not None:
        raise DomainError(
            "ADMIN_2FA_ALREADY_ENABLED", "Uwierzytelnianie dwuskładnikowe jest już włączone.", 409
        )
    secret = decrypt_secret(user.totp_secret_enc) if user.totp_secret_enc else None
    if secret is None:
        raise DomainError("ADMIN_2FA_NOT_STARTED", "Najpierw rozpocznij konfigurację 2FA.", 409)
    step = verify_code(secret, code, None)
    if step is None:
        raise DomainError("ADMIN_INVALID_CODE", INVALID_CODE, 422, NO_STORE)
    now = datetime.now(UTC)
    user.totp_enabled_at = now
    user.totp_last_step = step
    codes = await _store_recovery_codes(session, user)
    # Other sessions were opened without a second factor; end them.
    await session.execute(
        update(AdminSession)
        .where(
            AdminSession.admin_id == user.id,
            AdminSession.id != principal.session_id,
            AdminSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    session.add(_audit(user, "admin.2fa_enabled"))
    await session.commit()
    return codes


async def _require_password_and_code(
    session: AsyncSession, user: AdminUser, password: str, code: str
) -> None:
    try:
        ok = bool(await run_in_threadpool(hasher.verify, user.password_hash, password))
    except (VerifyMismatchError, InvalidHashError):
        ok = False
    if not ok or not await check_second_factor(session, user, code, datetime.now(UTC)):
        await session.commit()  # keep a consumed step / nothing else; do not leak which failed
        raise DomainError(
            "ADMIN_INVALID_CODE", "Nieprawidłowe hasło lub kod weryfikacyjny.", 422, NO_STORE
        )


async def disable_two_factor(
    session: AsyncSession, principal: AdminPrincipal, password: str, code: str
) -> None:
    if get_settings().ADMIN_REQUIRE_2FA:
        raise DomainError(
            "ADMIN_2FA_REQUIRED",
            "Uwierzytelnianie dwuskładnikowe jest wymagane w tym sklepie.",
            409,
        )
    user = await _locked_user(session, principal)
    if user.totp_enabled_at is None:
        raise DomainError("ADMIN_2FA_NOT_ENABLED", "2FA nie jest włączone.", 409)
    await _require_password_and_code(session, user, password, code)
    user.totp_secret_enc = None
    user.totp_enabled_at = None
    user.totp_last_step = None
    await session.execute(delete(AdminRecoveryCode).where(AdminRecoveryCode.admin_id == user.id))
    session.add(_audit(user, "admin.2fa_disabled"))
    await session.commit()


async def regenerate_recovery_codes(
    session: AsyncSession, principal: AdminPrincipal, password: str, code: str
) -> list[str]:
    user = await _locked_user(session, principal)
    if user.totp_enabled_at is None:
        raise DomainError("ADMIN_2FA_NOT_ENABLED", "2FA nie jest włączone.", 409)
    await _require_password_and_code(session, user, password, code)
    codes = await _store_recovery_codes(session, user)
    session.add(_audit(user, "admin.recovery_codes_regenerated"))
    await session.commit()
    return codes


async def remaining_recovery_codes(session: AsyncSession, admin_id: Any) -> int:
    rows = await session.scalars(
        select(AdminRecoveryCode.id).where(
            AdminRecoveryCode.admin_id == admin_id, AdminRecoveryCode.used_at.is_(None)
        )
    )
    return len(rows.all())


__all__ = [
    "begin_setup",
    "disable_two_factor",
    "enable_two_factor",
    "regenerate_recovery_codes",
    "remaining_recovery_codes",
]

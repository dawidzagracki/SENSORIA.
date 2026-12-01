"""Administrator login, logout and session introspection."""

from __future__ import annotations

import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from sensoria.config import get_settings
from sensoria.database import get_session
from sensoria.modules.admin.models import AdminSession

from . import mfa
from .auth import (
    NO_STORE,
    AdminPrincipal,
    complete_mfa_login,
    csrf_digest,
    login_admin,
    logout_admin,
    require_admin_session,
)
from .totp import sign_challenge

router = APIRouter(prefix="/auth", tags=["admin-auth"])
SessionDependency = Annotated[AsyncSession, Depends(get_session)]


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


@router.post("/login")
async def login(
    payload: LoginInput, request: Request, response: Response, session: SessionDependency
) -> dict[str, Any]:
    user, csrf = await login_admin(session, request, response, payload.email, payload.password)
    response.headers.update(NO_STORE)
    if csrf is None:
        return {"mfa_required": True, "challenge": sign_challenge(user.id)}
    return {
        "admin": _identity(user.id, user.email, user.display_name, user.role),
        "csrf_token": csrf,
    }


class MfaLoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge: str = Field(min_length=10, max_length=600)
    code: str = Field(min_length=6, max_length=32)


@router.post("/login/mfa")
async def login_mfa(
    payload: MfaLoginInput, request: Request, response: Response, session: SessionDependency
) -> dict[str, Any]:
    user, csrf = await complete_mfa_login(
        session, request, response, payload.challenge, payload.code
    )
    response.headers.update(NO_STORE)
    return {
        "admin": _identity(user.id, user.email, user.display_name, user.role),
        "csrf_token": csrf,
    }


def _identity(admin_id: Any, email: str, display_name: str, role: str) -> dict[str, str]:
    return {"id": str(admin_id), "email": email, "display_name": display_name, "role": role}


@router.get("/session")
async def current(
    response: Response,
    session: SessionDependency,
    principal: Annotated[AdminPrincipal, Depends(require_admin_session)],
) -> dict[str, Any]:
    """Return the identity and a freshly rotated CSRF token (the old one stops working)."""
    csrf = secrets.token_urlsafe(32)
    await session.execute(
        update(AdminSession)
        .where(AdminSession.id == principal.session_id)
        .values(csrf_hash=csrf_digest(csrf))
    )
    await session.commit()
    response.headers.update(NO_STORE)
    return {
        "csrf_token": csrf,
        "admin": _identity(principal.id, principal.email, principal.display_name, principal.role),
        "mfa": {
            "enabled": principal.mfa_enabled,
            "required": get_settings().ADMIN_REQUIRE_2FA,
            "recovery_codes_left": (
                await mfa.remaining_recovery_codes(session, principal.id)
                if principal.mfa_enabled
                else 0
            ),
        },
    }


@router.post("/logout", status_code=204)
async def logout(
    response: Response,
    session: SessionDependency,
    principal: Annotated[AdminPrincipal, Depends(require_admin_session)],
) -> None:
    await logout_admin(session, principal, response)


class CodeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=6, max_length=32)


class PasswordCodeInput(CodeInput):
    password: str = Field(min_length=1, max_length=256)


Principal = Annotated[AdminPrincipal, Depends(require_admin_session)]


@router.post("/2fa/setup")
async def two_factor_setup(
    response: Response, session: SessionDependency, principal: Principal
) -> dict[str, Any]:
    response.headers.update(NO_STORE)
    return await mfa.begin_setup(session, principal)


@router.post("/2fa/enable")
async def two_factor_enable(
    payload: CodeInput, response: Response, session: SessionDependency, principal: Principal
) -> dict[str, Any]:
    response.headers.update(NO_STORE)
    return {"recovery_codes": await mfa.enable_two_factor(session, principal, payload.code)}


@router.post("/2fa/disable", status_code=204)
async def two_factor_disable(
    payload: PasswordCodeInput, session: SessionDependency, principal: Principal
) -> None:
    await mfa.disable_two_factor(session, principal, payload.password, payload.code)


@router.post("/2fa/recovery-codes")
async def two_factor_recovery_codes(
    payload: PasswordCodeInput,
    response: Response,
    session: SessionDependency,
    principal: Principal,
) -> dict[str, Any]:
    response.headers.update(NO_STORE)
    return {
        "recovery_codes": await mfa.regenerate_recovery_codes(
            session, principal, payload.password, payload.code
        )
    }

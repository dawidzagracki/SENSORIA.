"""Create or reset administrators from the server shell (no default passwords exist)."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os

from sqlalchemy import delete, select

from sensoria.database import SessionFactory

from .auth import hasher, validate_new_password
from .models import ROLES, AdminRecoveryCode, AdminUser


async def upsert_admin(email: str, name: str, role: str, password: str) -> str:
    validate_new_password(password)
    async with SessionFactory() as session, session.begin():
        user = await session.scalar(select(AdminUser).where(AdminUser.email == email.lower()))
        encoded = hasher.hash(password)
        if user is None:
            session.add(
                AdminUser(
                    email=email.strip().lower(),
                    display_name=name,
                    password_hash=encoded,
                    role=role,
                )
            )
            return "created"
        user.password_hash, user.role, user.display_name = encoded, role, name
        user.is_active, user.failed_attempts, user.locked_until = True, 0, None
        return "updated"


async def reset_two_factor(email: str) -> str:
    """Recover an owner who lost both the authenticator and the recovery codes."""
    async with SessionFactory() as session, session.begin():
        user = await session.scalar(select(AdminUser).where(AdminUser.email == email.lower()))
        if user is None:
            return "not found"
        user.totp_secret_enc = None
        user.totp_enabled_at = None
        user.totp_last_step = None
        await session.execute(
            delete(AdminRecoveryCode).where(AdminRecoveryCode.admin_id == user.id)
        )
        user.failed_attempts, user.locked_until = 0, None
        return "2fa reset"


def main() -> None:
    parser = argparse.ArgumentParser(description="Utwórz lub zaktualizuj administratora.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="")
    parser.add_argument("--role", choices=ROLES, default="owner")
    parser.add_argument(
        "--reset-2fa", action="store_true", help="wyłącz 2FA tego konta (utrata telefonu i kodów)"
    )
    args = parser.parse_args()
    if args.reset_2fa:
        print(asyncio.run(reset_two_factor(args.email)))
        return
    if not args.name:
        parser.error("--name jest wymagane")
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Hasło: ")
    print(asyncio.run(upsert_admin(args.email, args.name, args.role, password)))


if __name__ == "__main__":
    main()

"""RFC 6238 time-based one-time passwords, recovery codes and the short-lived login challenge.

No third-party OTP library: HMAC-SHA1, 6 digits, 30 s steps (what every authenticator app expects).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from urllib.parse import quote
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken

from sensoria.config import get_settings

STEP_SECONDS = 30
DIGITS = 6
WINDOW = 1  # accept one step of clock drift either way
CHALLENGE_TTL_SECONDS = 300
RECOVERY_CODE_COUNT = 10
_RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
ISSUER = "Sensoria"


def new_secret() -> str:
    """160-bit random secret, base32 without padding (the authenticator-app format)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


def code_at(secret: str, step: int) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def verify_code(
    secret: str, code: str, last_step: int | None, now: float | None = None
) -> int | None:
    """Return the matched time step, or None. A step at or before `last_step` is a replay."""
    cleaned = "".join(code.split())
    if len(cleaned) != DIGITS or not cleaned.isdigit():
        return None
    current = int((time.time() if now is None else now) // STEP_SECONDS)
    matched: int | None = None
    for step in range(current - WINDOW, current + WINDOW + 1):
        # Evaluate every candidate so timing does not reveal which step matched.
        if hmac.compare_digest(code_at(secret, step), cleaned) and (
            last_step is None or step > last_step
        ):
            matched = step
    return matched


def provisioning_uri(secret: str, email: str) -> str:
    label = quote(f"{ISSUER}:{email}", safe="")
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}"
        f"&algorithm=SHA1&digits={DIGITS}&period={STEP_SECONDS}"
    )


def _fernet() -> Fernet:
    seed = hashlib.sha256(
        b"admin-totp:" + get_settings().SECRET_KEY.get_secret_value().encode()
    ).digest()
    return Fernet(base64.urlsafe_b64encode(seed))


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str | None:
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken:
        return None


def generate_recovery_codes() -> list[str]:
    def one() -> str:
        raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(10))
        return f"{raw[:5]}-{raw[5:]}"

    return [one() for _ in range(RECOVERY_CODE_COUNT)]


def normalize_recovery_code(code: str) -> str:
    return "".join(code.lower().split())


def _challenge_key() -> bytes:
    return hashlib.sha256(
        b"admin-mfa-challenge:" + get_settings().SECRET_KEY.get_secret_value().encode()
    ).digest()


def sign_challenge(admin_id: UUID, now: float | None = None) -> str:
    """Proof that the password step succeeded; useless without a valid code."""
    payload = json.dumps(
        {
            "sub": str(admin_id),
            "exp": int((time.time() if now is None else now) + CHALLENGE_TTL_SECONDS),
        },
        separators=(",", ":"),
    ).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(_challenge_key(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def read_challenge(token: str, now: float | None = None) -> UUID | None:
    body, _, signature = token.partition(".")
    expected = hmac.new(_challenge_key(), body.encode(), hashlib.sha256).hexdigest()
    if not body or not hmac.compare_digest(signature, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if float(data["exp"]) < (time.time() if now is None else now):
            return None
        return UUID(str(data["sub"]))
    except (ValueError, KeyError, TypeError):
        return None

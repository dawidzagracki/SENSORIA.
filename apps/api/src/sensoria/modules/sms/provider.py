"""SMS provider adapter (SMSAPI.pl HTTP API). Nothing is sent while the token is empty."""

from __future__ import annotations

import asyncio
import json
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from sensoria.config import Settings


class TransientSmsError(Exception):
    """Retryable provider problem (timeout, 5xx)."""


class PermanentSmsError(Exception):
    """Rejected message (bad number, bad credentials); do not retry."""


class SmsProvider(Protocol):
    async def send(self, to: str, text: str) -> str: ...


def sms_configured(settings: Settings) -> bool:
    return bool(settings.SMS_API_TOKEN and settings.SMS_SENDER)


class SmsApiProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _send_blocking(self, to: str, text: str) -> str:
        s = self.settings
        assert s.SMS_API_TOKEN and s.SMS_SENDER
        form = urlencode(
            {
                "to": to.lstrip("+"),
                "message": text,
                "from": s.SMS_SENDER,
                "format": "json",
                "encoding": "utf-8",
            }
        ).encode()
        request = HttpRequest(  # noqa: S310 - endpoint is operator configuration
            s.SMS_API_URL,
            data=form,
            method="POST",
            headers={
                "Authorization": f"Bearer {s.SMS_API_TOKEN.get_secret_value()}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urlopen(request, timeout=15) as response:  # noqa: S310
                payload = json.loads(response.read(100_000))
        except HTTPError as error:
            if 400 <= error.code < 500 and error.code != 429:
                raise PermanentSmsError(f"http_{error.code}") from error
            raise TransientSmsError(f"http_{error.code}") from error
        except (URLError, TimeoutError, OSError, ValueError) as error:
            raise TransientSmsError(type(error).__name__) from error
        if isinstance(payload, dict) and payload.get("error") is not None:
            code = str(payload.get("error"))
            # 8, 11, 13, 14, 17 and 101-103 are client/credential/number problems in SMSAPI.
            raise PermanentSmsError(f"api_{code}")
        items = payload.get("list") if isinstance(payload, dict) else None
        if isinstance(items, list) and items and isinstance(items[0], dict):
            return str(items[0].get("id") or "")
        raise TransientSmsError("unexpected_response")

    async def send(self, to: str, text: str) -> str:
        return await asyncio.to_thread(self._send_blocking, to, text)

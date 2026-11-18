"""SMS outbox worker: claim, send outside the transaction, record the outcome with backoff."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from sensoria.config import get_settings
from sensoria.database import SessionFactory

from .models import SmsOutbox
from .provider import (
    PermanentSmsError,
    SmsApiProvider,
    SmsProvider,
    TransientSmsError,
    sms_configured,
)

logger = logging.getLogger("sensoria.sms")
MAX_ATTEMPTS = 5
BACKOFF = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
)
STALE_LOCK = timedelta(minutes=15)


async def process_sms_outbox(
    session_factory: async_sessionmaker[AsyncSession] = SessionFactory,
    *,
    provider: SmsProvider | None = None,
    batch_size: int = 20,
    now: datetime | None = None,
) -> dict[str, int]:
    settings = get_settings()
    active = provider
    if active is None:
        if not sms_configured(settings):
            return {"sent": 0, "retry": 0, "failed": 0, "skipped_unconfigured": 1}
        active = SmsApiProvider(settings)
    moment = now or datetime.now(UTC)
    counts = {"sent": 0, "retry": 0, "failed": 0, "skipped_unconfigured": 0}
    async with session_factory() as session, session.begin():
        rows = list(
            (
                await session.scalars(
                    select(SmsOutbox)
                    .where(
                        or_(
                            SmsOutbox.status.in_(("pending", "retry"))
                            & (SmsOutbox.next_attempt_at <= func.now()),
                            (SmsOutbox.status == "sending")
                            & (SmsOutbox.locked_at <= moment - STALE_LOCK),
                        )
                    )
                    .order_by(SmsOutbox.next_attempt_at, SmsOutbox.id)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            ).all()
        )
        for row in rows:
            row.status = "sending"
            row.locked_at = moment
            row.attempts += 1
        claimed = [(row.id, row.recipient, row.body, row.attempts) for row in rows]
    outcomes: list[tuple[UUID, str, str | None, str | None]] = []
    for sms_id, to, body, attempts in claimed:
        try:
            provider_id = await active.send(to, body)
            outcomes.append((sms_id, "sent", provider_id, None))
        except PermanentSmsError as error:
            outcomes.append((sms_id, "failed", None, str(error)[:200]))
        except (TransientSmsError, OSError) as error:
            status = "failed" if attempts >= MAX_ATTEMPTS else "retry"
            outcomes.append((sms_id, status, None, (str(error) or type(error).__name__)[:200]))
        except Exception as error:
            logger.error("Nieoczekiwany błąd wysyłki SMS [%s].", type(error).__name__)
            status = "failed" if attempts >= MAX_ATTEMPTS else "retry"
            outcomes.append((sms_id, status, None, type(error).__name__))
    async with session_factory() as session, session.begin():
        for sms_id, status, message_id, error_code in outcomes:
            locked = await session.get(SmsOutbox, sms_id, with_for_update=True)
            if locked is None:
                continue
            row = locked
            row.status = status
            row.locked_at = None
            row.last_error = error_code
            if status == "sent":
                row.sent_at = moment
                row.provider_message_id = message_id
            elif status == "retry":
                row.next_attempt_at = moment + BACKOFF[min(row.attempts, len(BACKOFF)) - 1]
            counts[status] += 1
    return counts


async def sms_scheduler() -> None:
    interval = get_settings().MAIL_WORKER_INTERVAL_SECONDS
    while True:
        await asyncio.sleep(interval)
        try:
            await process_sms_outbox()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.error("Worker SMS zakończył się błędem [%s].", type(error).__name__)

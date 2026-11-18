"""Payment orchestration: session start, trusted webhook processing and order status."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from sensoria.config import Settings, get_settings
from sensoria.modules.catalog.inventory import record_paid_order_inventory
from sensoria.modules.documents.service import issue_after_payment
from sensoria.modules.library.models import Entitlement
from sensoria.modules.library.service import grant_entitlements_for_paid_order
from sensoria.modules.mail.outbox import enqueue_mail
from sensoria.modules.ops.alerts import describe, notify_owner
from sensoria.modules.orders.models import Order, OrderItem
from sensoria.modules.orders.service import record_paid_discount_use
from sensoria.modules.orders.shipments import mark_fulfillment_ready_after_payment
from sensoria.modules.vouchers.service import issue_vouchers_for_paid_order
from sensoria.shared.audit_log import ActorType, AuditLog
from sensoria.shared.errors import DomainError

from .models import Payment, PaymentEvent
from .stripe_client import create_checkout_session, stripe_configured
from .tokens import order_access_token, verify_order_access_token

logger = logging.getLogger("sensoria.payments")

METHODS = {"blik": ["blik"], "card": ["card"], "wallet": ["card"]}
SUCCESS_EVENTS = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}
FAILURE_EVENTS = {"checkout.session.async_payment_failed"}
EXPIRY_EVENTS = {"checkout.session.expired"}


def _authorized_order_query(order_id: UUID, token: str) -> None:
    if not verify_order_access_token(order_id, token):
        # Same response as a missing order so identifiers cannot be probed.
        raise DomainError("ORDER_NOT_FOUND", "Nie znaleziono zamówienia.", 404)


async def start_payment(
    session: AsyncSession, settings: Settings, *, order_id: UUID, token: str, site_url: str
) -> Payment:
    """Return the live hosted session for a pending order, creating a new attempt if needed."""
    _authorized_order_query(order_id, token)
    if not stripe_configured(settings):
        raise DomainError(
            "PAYMENT_NOT_CONFIGURED", "Płatności online nie są jeszcze skonfigurowane.", 503
        )
    async with session.begin():
        order = await session.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if order is None:
            raise DomainError("ORDER_NOT_FOUND", "Nie znaleziono zamówienia.", 404)
        if order.status == "paid":
            raise DomainError("ORDER_ALREADY_PAID", "To zamówienie jest już opłacone.", 409)
        if order.status != "pending_payment":
            raise DomainError("ORDER_NOT_PAYABLE", "Zamówienie wygasło lub zostało anulowane.", 409)
        if order.amount_due_grosz <= 0:
            raise DomainError("ORDER_NOTHING_TO_PAY", "Zamówienie nie wymaga płatności.", 409)
        attempts = list(
            (
                await session.scalars(
                    select(Payment).where(Payment.order_id == order_id).order_by(Payment.attempt)
                )
            ).all()
        )
        now = datetime.now(UTC)
        pending = next((p for p in attempts if p.status == "pending"), None)
        if (
            pending is not None
            and pending.checkout_url
            and pending.session_expires_at is not None
            and pending.session_expires_at > now
        ):
            return pending
        if pending is not None:
            pending.status = "expired"
            await session.flush()
        attempt_number = (attempts[-1].attempt + 1) if attempts else 1
        created = await create_checkout_session(
            settings,
            order_id=str(order.id),
            order_number=order.public_number or str(order.id),
            email=order.email,
            amount_grosz=order.amount_due_grosz,
            methods=METHODS.get(order.payment_method, ["card"]),
            success_url=(f"{site_url}/zamowienie/potwierdzenie?order={order.id}&token={token}"),
            cancel_url=f"{site_url}/zamowienie/potwierdzenie?order={order.id}&token={token}",
            attempt=attempt_number,
        )
        payment = Payment(
            order_id=order.id,
            provider="stripe",
            provider_session_id=created.session_id,
            provider_payment_intent_id=created.payment_intent_id,
            checkout_url=created.url,
            method=order.payment_method,
            amount_grosz=order.amount_due_grosz,
            currency="PLN",
            attempt=attempt_number,
            session_expires_at=datetime.fromtimestamp(created.expires_at, UTC),
        )
        session.add(payment)
        await session.flush()
        return payment


async def _confirm_paid(session: AsyncSession, order: Order, payment: Payment) -> None:
    """Run every payment-confirmed side effect inside the caller's transaction."""
    paid_at = datetime.now(UTC)
    payment.status = "succeeded"
    payment.paid_at = paid_at
    order.status = "paid"
    await session.flush()
    if order.discount_code_id is not None:
        await record_paid_discount_use(
            session, discount_code_id=order.discount_code_id, order_id=order.id
        )
    await record_paid_order_inventory(session, order.id, confirmed_at=paid_at)
    await issue_vouchers_for_paid_order(session, order.id, now=paid_at)
    await grant_entitlements_for_paid_order(session, order.id, now=paid_at)
    await issue_after_payment(session, order.id)
    await _queue_paid_mails(session, order)
    await mark_fulfillment_ready_after_payment(session, order_id=order.id, paid_at=paid_at)
    await _link_to_verified_account(session, order, paid_at)
    session.add(
        AuditLog(
            actor_type=ActorType.SYSTEM,
            actor_id=None,
            entity_type="order",
            entity_id=order.id,
            action="order.payment.confirmed",
            payload={"payment_id": str(payment.id), "amount_grosz": payment.amount_grosz},
        )
    )
    await session.flush()


def _snapshot_amount(order: Order, kind: str) -> int:
    """Frozen settlement figures only; never recalculated from current prices."""
    calc = order.calculation_snapshot if isinstance(order.calculation_snapshot, dict) else {}
    if kind == "delivery":
        delivery = calc.get("delivery")
        if isinstance(delivery, dict) and delivery.get("resolved"):
            value = delivery.get("gross_grosz", 0)
            return value if isinstance(value, int) and value > 0 else 0
        return 0
    value = calc.get("discount_grosz", 0)
    return value if isinstance(value, int) and value > 0 else 0


def _delivery_summary(order: Order) -> str | None:
    """Where the parcel goes, for the confirmation page (point or courier address)."""
    shipping = order.shipping_data or {}
    point = order.delivery_point_snapshot or {}
    if point:
        place = f"{point.get('postal_code', '')} {point.get('city', '')}".strip()
        return f"{point.get('name', 'Paczkomat')}, {point.get('street', '')}, {place}"
    address = shipping.get("address") or {}
    if shipping.get("method") == "courier" and address:
        place = f"{address.get('postal_code', '')} {address.get('city', '')}".strip()
        return f"{address.get('street', '')}, {place}"
    return None


async def _link_to_verified_account(session: AsyncSession, order: Order, at: datetime) -> None:
    """A purchase made with the address of a verified account belongs to that account at once."""
    if order.customer_id is not None:
        return
    from sensoria.modules.accounts.models import Customer
    from sensoria.modules.accounts.purchase_linking import reconcile_guest_purchases

    customer_id = await session.scalar(
        select(Customer.id).where(
            Customer.email == order.email.strip().lower(),
            Customer.email_verified_at.is_not(None),
            Customer.deleted_at.is_(None),
        )
    )
    if customer_id is not None:
        await reconcile_guest_purchases(session, customer_id, source="payment", at=at)


def _order_url(order: Order) -> str:
    origin = get_settings().SITE_URL or ""
    token = order_access_token(order.id)
    return f"{origin}/zamowienie/potwierdzenie?order={order.id}&token={token}"


async def _queue_paid_mails(session: AsyncSession, order: Order) -> None:
    """Order confirmation and digital access mails are queued with the payment commit."""
    number = order.public_number or str(order.id)
    await enqueue_mail(
        session,
        template_key="order_confirmation",
        recipient=order.email,
        variables={
            "order_number": number,
            "amount_grosz": order.amount_due_grosz,
            "order_url": _order_url(order),
        },
        idempotency_key=f"order-confirmation:{order.id}",
        order_id=order.id,
    )
    titles = list(
        (
            await session.scalars(
                select(OrderItem.product_name_snapshot)
                .join(Entitlement, Entitlement.order_item_id == OrderItem.id)
                .where(Entitlement.order_id == order.id)
                .order_by(OrderItem.id)
            )
        ).all()
    )
    if titles:
        await enqueue_mail(
            session,
            template_key="digital_access",
            recipient=order.email,
            variables={
                "order_number": number,
                "titles": [title or "Materiał" for title in titles],
                "library_url": _order_url(order),
            },
            idempotency_key=f"digital-access:{order.id}",
            order_id=order.id,
        )


def _session_object(event: dict[str, Any]) -> dict[str, Any]:
    data = event.get("data")
    obj = data.get("object") if isinstance(data, dict) else None
    return obj if isinstance(obj, dict) else {}


async def process_event(session: AsyncSession, event: dict[str, Any]) -> str:
    """Apply one verified provider event exactly once and return its outcome."""
    event_id = str(event["id"])
    event_type = str(event.get("type", ""))
    async with session.begin():
        inserted = await session.scalar(
            pg_insert(PaymentEvent)
            .values(
                provider="stripe",
                provider_event_id=event_id,
                event_type=event_type[:100],
                outcome="processing",
                summary={},
            )
            .on_conflict_do_nothing(index_elements=["provider", "provider_event_id"])
            .returning(PaymentEvent.id)
        )
        if inserted is None:
            return "duplicate"
        ledger = await session.get(PaymentEvent, inserted)
        assert ledger is not None
        relevant = event_type in SUCCESS_EVENTS | FAILURE_EVENTS | EXPIRY_EVENTS
        if not relevant:
            ledger.outcome = "ignored"
            return "ignored"
        obj = _session_object(event)
        session_id = obj.get("id")
        payment = (
            await session.scalar(
                select(Payment)
                .where(Payment.provider_session_id == str(session_id))
                .with_for_update()
            )
            if isinstance(session_id, str)
            else None
        )
        if payment is None:
            ledger.outcome = "unknown_session"
            logger.warning("Zdarzenie płatności dla nieznanej sesji [%s].", event_type)
            return "unknown_session"
        ledger.payment_id = payment.id
        order = await session.scalar(
            select(Order).where(Order.id == payment.order_id).with_for_update()
        )
        assert order is not None
        intent = obj.get("payment_intent")
        if isinstance(intent, str):
            payment.provider_payment_intent_id = intent
        if event_type in SUCCESS_EVENTS:
            if obj.get("payment_status") != "paid":
                ledger.outcome = "awaiting_async_payment"
                return ledger.outcome
            if payment.status == "succeeded" or order.status == "paid":
                ledger.outcome = "already_paid"
                return ledger.outcome
            amount_ok = obj.get("amount_total") == order.amount_due_grosz
            currency_ok = str(obj.get("currency", "")).lower() == "pln"
            if not (amount_ok and currency_ok):
                payment.status = "amount_mismatch"
                payment.failure_code = "amount_mismatch"
                session.add(
                    AuditLog(
                        actor_type=ActorType.SYSTEM,
                        actor_id=None,
                        entity_type="payment",
                        entity_id=payment.id,
                        action="payment.amount_mismatch",
                        payload={"order_id": str(order.id)},
                    )
                )
                await notify_owner(
                    session,
                    key=f"amount-mismatch:{payment.id}",
                    title="Niezgodna kwota płatności",
                    lines=describe(
                        zamowienie=order.public_number,
                        oczekiwano_gr=order.amount_due_grosz,
                        otrzymano_gr=obj.get("amount_total"),
                    ),
                )
                ledger.outcome = "amount_mismatch"
                return ledger.outcome
            await _confirm_paid(session, order, payment)
            ledger.outcome = "paid"
            return ledger.outcome
        if payment.status == "pending":
            payment.status = "failed" if event_type in FAILURE_EVENTS else "expired"
            payment.failure_code = "async_payment_failed" if event_type in FAILURE_EVENTS else None
            session.add(
                AuditLog(
                    actor_type=ActorType.SYSTEM,
                    actor_id=None,
                    entity_type="payment",
                    entity_id=payment.id,
                    action=f"payment.{payment.status}",
                    payload={"order_id": str(order.id), "attempt": payment.attempt},
                )
            )
            await notify_owner(
                session,
                key=f"payment-{payment.status}:{payment.id}",
                title="Nieudana płatność"
                if payment.status == "failed"
                else "Wygasła sesja płatności",
                lines=describe(zamowienie=order.public_number, proba=payment.attempt),
            )
            if order.status == "pending_payment":
                await enqueue_mail(
                    session,
                    template_key="payment_failed",
                    recipient=order.email,
                    variables={
                        "order_number": order.public_number or str(order.id),
                        "retry_url": _order_url(order),
                    },
                    idempotency_key=f"payment-failed:{payment.id}",
                    order_id=order.id,
                )
        ledger.outcome = payment.status
        return ledger.outcome


async def order_status_view(session: AsyncSession, *, order_id: UUID, token: str) -> dict[str, Any]:
    """Public confirmation payload; contains no card data and no other buyers' information."""
    _authorized_order_query(order_id, token)
    order = await session.scalar(select(Order).where(Order.id == order_id))
    if order is None:
        raise DomainError("ORDER_NOT_FOUND", "Nie znaleziono zamówienia.", 404)
    latest = await session.scalar(
        select(Payment)
        .where(Payment.order_id == order_id)
        .order_by(Payment.attempt.desc())
        .limit(1)
    )
    items = list(
        (
            await session.scalars(
                select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)
            )
        ).all()
    )
    local, _, domain = order.email.partition("@")
    masked = f"{local[:1]}***@{domain}"
    shipping = order.shipping_data or {}
    summary = _delivery_summary(order)
    return {
        "order_id": order.id,
        "public_number": order.public_number,
        "status": order.status,
        "payment_status": latest.status if latest else None,
        "payment_method": order.payment_method,
        "amount_due_grosz": order.amount_due_grosz,
        "delivery_grosz": _snapshot_amount(order, "delivery"),
        "discount_grosz": _snapshot_amount(order, "discount"),
        "email_masked": masked,
        "created_at": order.created_at,
        "requires_shipping": bool(shipping),
        "delivery_method": shipping.get("method"),
        "delivery_summary": summary,
        "items": [
            {
                "name": item.product_name_snapshot,
                "quantity": item.quantity,
                "unit_price_grosz": item.unit_price_snapshot,
                "is_voucher": item.voucher_snapshot is not None,
            }
            for item in items
        ],
        "can_retry_payment": order.status == "pending_payment"
        and (latest is None or latest.status in {"failed", "expired", "pending"}),
        "server_time": datetime.now(UTC),
    }

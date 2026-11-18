"""Admin customers = every buyer (guest or account); fulfilment views are physical-only."""

from __future__ import annotations

import pytest
from sensoria.config import Settings
from sensoria.modules.catalog.types import ProductKind

from . import test_cart
from .admin_helpers import admin_headers, create_admin
from .test_cart import CartEnvironment
from .test_email_code import _audiobook
from .test_library import _pay, uploads
from .test_payments import _checkout, stripe_settings

cart_environment = test_cart.cart_environment
__all__ = ["cart_environment", "stripe_settings", "uploads"]


@pytest.mark.asyncio
async def test_guest_buyer_is_listed_as_a_customer_without_an_account(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    await create_admin(factory, "owner@example.com")
    checkout = await _checkout(client, ProductKind.AUDIOBOOK, factory, product=_audiobook())
    await _pay(client, checkout, factory)
    staff = await admin_headers(client, "owner@example.com")

    listing = (await client.get("/admin/customers", headers=staff)).json()
    assert listing["total"] == 1
    row = listing["items"][0]
    assert row["email"] == "buyer@example.com"
    assert row["has_account"] is False and row["customer_id"] is None
    assert row["orders_count"] == 1 and row["paid_total_grosz"] == 7900

    detail = await client.get("/admin/customers/detail?email=BUYER@example.com", headers=staff)
    assert detail.status_code == 200
    body = detail.json()
    assert body["has_account"] is False and body["orders_count"] == 1
    assert (
        await client.get("/admin/customers/detail?email=nikt@example.com", headers=staff)
    ).status_code == 404
    assert (await client.get("/admin/customers?q=buyer", headers=staff)).json()["total"] == 1
    assert (await client.get("/admin/customers?q=zzz", headers=staff)).json()["total"] == 0


@pytest.mark.asyncio
async def test_digital_orders_never_appear_in_the_shipping_queue(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    await create_admin(factory, "owner@example.com")
    checkout = await _checkout(client, ProductKind.AUDIOBOOK, factory, product=_audiobook())
    await _pay(client, checkout, factory)
    staff = await admin_headers(client, "owner@example.com")

    queue = (
        await client.get(
            "/admin/orders?status=paid&fulfillment=awaiting_fulfillment", headers=staff
        )
    ).json()
    assert queue["total"] == 0
    everything = (await client.get("/admin/orders?status=paid", headers=staff)).json()
    assert everything["total"] == 1 and everything["items"][0]["requires_shipping"] is False
    dashboard = (await client.get("/admin/dashboard", headers=staff)).json()
    assert dashboard["attention"]["orders_awaiting_shipment"] == 0

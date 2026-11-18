"""PDF as a course: chapters from the outline (or page ranges), rendered pages, progress."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from reportlab.pdfgen import canvas
from sensoria.config import Settings
from sensoria.modules.catalog.types import ProductKind
from sensoria.modules.library.models import ProductFile
from sensoria.modules.library.pdf_course import build_chapters, render_page
from sensoria.modules.storage.service import StorageService
from sensoria.shared.errors import DomainError
from sqlalchemy import select

from . import test_cart
from .test_cart import CartEnvironment
from .test_library import _pay, uploads
from .test_payments import _checkout, stripe_settings

cart_environment = test_cart.cart_environment
__all__ = ["cart_environment", "stripe_settings", "uploads"]


def _pdf(pages: int, outline: dict[int, str] | None = None) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for number in range(pages):
        if outline and number in outline:
            pdf.bookmarkPage(f"p{number}")
            pdf.addOutlineEntry(outline[number], f"p{number}", 0)
        pdf.drawString(72, 700, f"Strona {number + 1}")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_outline_entries_become_chapters(tmp_path: Path) -> None:
    path = tmp_path / "kurs.pdf"
    path.write_bytes(_pdf(6, {0: "Lekcja 1", 2: "Lekcja 2", 5: "Lekcja 3"}))
    total, chapters = build_chapters(path)
    assert total == 6
    assert [(c.title, c.start, c.end) for c in chapters] == [
        ("Lekcja 1", 0, 1),
        ("Lekcja 2", 2, 4),
        ("Lekcja 3", 5, 5),
    ]
    assert [c.position for c in chapters] == [0, 1, 2]
    assert sum(c.page_count for c in chapters) == total


def test_missing_first_bookmark_gets_a_leading_chapter(tmp_path: Path) -> None:
    path = tmp_path / "kurs.pdf"
    path.write_bytes(_pdf(5, {2: "Rozdział A", 4: "Rozdział B"}))
    _, chapters = build_chapters(path)
    assert chapters[0].title == "Początek" and chapters[0].start == 0 and chapters[0].end == 1
    assert chapters[-1].end == 4


def test_without_outline_pages_are_split_into_ranges(tmp_path: Path) -> None:
    path = tmp_path / "plain.pdf"
    path.write_bytes(_pdf(12))
    total, chapters = build_chapters(path)
    assert total == 12
    assert [c.title for c in chapters] == ["Strony 1–5", "Strony 6–10", "Strony 11–12"]
    single = tmp_path / "one.pdf"
    single.write_bytes(_pdf(1))
    assert build_chapters(single)[1][0].title == "Strona 1"


def test_render_page_returns_png_and_validates_the_page_number(tmp_path: Path) -> None:
    path = tmp_path / "plain.pdf"
    path.write_bytes(_pdf(2))
    png = render_page(path, 1, 800)
    assert png.startswith(b"\x89PNG")
    assert len(png) > 1000
    with pytest.raises(DomainError):
        render_page(path, 3)
    with pytest.raises(DomainError):
        render_page(path, 0)


async def _course_checkout(client: Any, factory: Any) -> tuple[str, str, str]:
    checkout = await _checkout(client, ProductKind.DIGITAL, factory)
    async with factory() as session:
        from sensoria.modules.orders.models import OrderItem

        product_id = (await session.scalar(select(OrderItem.product_id))) or UUID(int=0)
    async with factory() as session, session.begin():
        stored = await StorageService().store_file(
            session,
            category="products",
            scope_id=product_id,
            year=2026,
            content=_pdf(6, {0: "Lekcja 1", 3: "Lekcja 2"}),
            original_name="kurs.pdf",
            mime_type="application/pdf",
        )
        session.add(
            ProductFile(product_id=product_id, stored_file_id=stored.id, kind="pdf", label="Kurs")
        )
    await _pay(client, checkout, factory)
    token = checkout["access_token"]
    library = (
        await client.get(f"/library/orders/{checkout['order_id']}?order_token={token}")
    ).json()
    return library["items"][0]["id"], token, checkout["order_id"]


@pytest.mark.asyncio
async def test_pdf_without_editorial_chapters_opens_as_a_course(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    ent, token, order_id = await _course_checkout(client, factory)

    library = (await client.get(f"/library/orders/{order_id}?order_token={token}")).json()
    item = library["items"][0]
    assert item["has_reader"] is True and item["chapters_total"] == 2

    detail = (await client.get(f"/library/entitlements/{ent}?order_token={token}")).json()
    assert detail["reader_mode"] == "pdf" and detail["pdf_file_id"]
    assert [c["title"] for c in detail["reader_chapters"]] == ["Lekcja 1", "Lekcja 2"]
    assert [c["page_count"] for c in detail["reader_chapters"]] == [3, 3]
    assert detail["total_pages"] == 6

    chapter = (
        await client.get(f"/library/entitlements/{ent}/chapters/1?order_token={token}")
    ).json()
    assert chapter["title"] == "Lekcja 2" and chapter["total_chapters"] == 2
    assert [b["page"] for b in chapter["blocks"]] == [4, 5, 6]
    assert all(b["type"] == "pdf_page" for b in chapter["blocks"])
    assert "buyer@example.com" in chapter["footer"]
    assert (
        await client.get(f"/library/entitlements/{ent}/chapters/2?order_token={token}")
    ).status_code == 404


@pytest.mark.asyncio
async def test_course_pages_are_images_and_protected(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    ent, token, _ = await _course_checkout(client, factory)
    page = await client.get(f"/library/entitlements/{ent}/pages/2?order_token={token}")
    assert page.status_code == 200
    assert page.headers["content-type"] == "image/png"
    assert page.content.startswith(b"\x89PNG")
    assert "private" in page.headers["cache-control"]
    assert (
        await client.get(f"/library/entitlements/{ent}/pages/7?order_token={token}")
    ).status_code == 404
    assert (await client.get(f"/library/entitlements/{ent}/pages/1")).status_code == 401
    wrong = await client.get(f"/library/entitlements/{ent}/pages/1?order_token={'a' * 20}")
    assert wrong.status_code == 404
    assert (
        await client.get(f"/library/entitlements/{ent}/pages/1?order_token={token}&width=100")
    ).status_code == 422


@pytest.mark.asyncio
async def test_course_progress_is_saved_and_returned(
    cart_environment: CartEnvironment, stripe_settings: Settings
) -> None:
    client, factory = cart_environment
    ent, token, _ = await _course_checkout(client, factory)
    saved = await client.put(
        f"/library/entitlements/{ent}/progress?order_token={token}",
        json={"position": 1, "completed_position": 0, "offset_seconds": 5},
    )
    assert saved.status_code == 204
    detail = (await client.get(f"/library/entitlements/{ent}?order_token={token}")).json()
    assert detail["progress"]["position"] == 1
    assert detail["progress"]["completed"] == [0]

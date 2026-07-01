"""Tests del servicio PDF: chunking y normalización de bbox."""
import fitz

from app.services import pdf


def _sample_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text((50, 100), "Manual del producto", fontsize=20)
    page.insert_text((50, 200), "Para encender el dispositivo pulse el botón verde.", fontsize=12)
    page2 = doc.new_page(width=600, height=800)
    page2.insert_text((50, 150), "La garantía cubre dos años.", fontsize=12)
    return doc.tobytes()


def test_render_pages():
    pages = pdf.render_pages(_sample_pdf(), zoom=2.0)
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert pages[0].png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    # zoom 2.0 sobre 600x800 => 1200x1600
    assert pages[0].width == 1200
    assert pages[0].height == 1600


def test_extract_chunks_bbox_normalized():
    chunks = pdf.extract_chunks(_sample_pdf())
    assert len(chunks) >= 2
    # Las páginas son 1-indexadas y aparecen ambas.
    assert {c.page_number for c in chunks} == {1, 2}
    for c in chunks:
        assert len(c.bbox) == 4
        x0, y0, x1, y1 = c.bbox
        # bbox normalizado en 0..1 y bien ordenado.
        assert 0.0 <= x0 <= x1 <= 1.0
        assert 0.0 <= y0 <= y1 <= 1.0
        assert c.text.strip()


def test_chunk_contains_expected_text():
    chunks = pdf.extract_chunks(_sample_pdf())
    joined = " ".join(c.text for c in chunks)
    assert "botón verde" in joined
    assert "garantía" in joined

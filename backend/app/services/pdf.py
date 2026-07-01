"""Procesado de PDF con PyMuPDF: render de páginas y extracción de chunks con bbox.

La clave de la "referencia visual exacta" está aquí: por cada chunk de texto guardamos
el número de página y la unión de los bounding boxes de los bloques que lo componen,
NORMALIZADOS al tamaño de la página (0..1). El frontend usa ese rectángulo para resaltar
la zona exacta sobre la imagen de la página renderizada.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import fitz  # PyMuPDF


@dataclass
class RenderedPage:
    page_number: int  # 1-indexado
    png_bytes: bytes
    width: int  # px del render
    height: int  # px del render


@dataclass
class Chunk:
    page_number: int  # 1-indexado
    text: str
    # bbox normalizado [x0, y0, x1, y1] en 0..1 respecto al tamaño de la página
    bbox: list[float] = field(default_factory=list)


def _union_bbox(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    return (x0, y0, x1, y1)


def render_pages(pdf_bytes: bytes, zoom: float = 2.0) -> list[RenderedPage]:
    """Renderiza cada página del PDF a PNG al zoom indicado."""
    pages: list[RenderedPage] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        matrix = fitz.Matrix(zoom, zoom)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            pages.append(
                RenderedPage(
                    page_number=i + 1,
                    png_bytes=pix.tobytes("png"),
                    width=pix.width,
                    height=pix.height,
                )
            )
    return pages


def extract_chunks(
    pdf_bytes: bytes,
    max_chars: int = 1600,
    overlap_blocks: int = 1,
) -> list[Chunk]:
    """Extrae chunks de texto agrupando bloques contiguos de la misma página.

    Cada chunk conserva la unión normalizada de los bbox de sus bloques, lo que permite
    resaltar la zona exacta del PDF que originó el fragmento recuperado.
    """
    chunks: list[Chunk] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_index, page in enumerate(doc):
            page_rect = page.rect
            pw, ph = page_rect.width, page_rect.height
            if pw <= 0 or ph <= 0:
                continue

            data = page.get_text("dict")
            # Bloques de texto con su bbox y texto concatenado.
            blocks: list[tuple[str, tuple[float, float, float, float]]] = []
            for block in data.get("blocks", []):
                if block.get("type") != 0:  # 0 = texto
                    continue
                lines_text: list[str] = []
                for line in block.get("lines", []):
                    spans = [s.get("text", "") for s in line.get("spans", [])]
                    line_text = "".join(spans).strip()
                    if line_text:
                        lines_text.append(line_text)
                text = "\n".join(lines_text).strip()
                if not text:
                    continue
                blocks.append((text, tuple(block["bbox"])))

            # Agrupar bloques en chunks limitados por max_chars.
            current_texts: list[str] = []
            current_boxes: list[tuple[float, float, float, float]] = []

            def flush() -> None:
                if not current_texts:
                    return
                ux0, uy0, ux1, uy1 = _union_bbox(current_boxes)
                chunks.append(
                    Chunk(
                        page_number=page_index + 1,
                        text="\n\n".join(current_texts).strip(),
                        bbox=[
                            round(ux0 / pw, 5),
                            round(uy0 / ph, 5),
                            round(ux1 / pw, 5),
                            round(uy1 / ph, 5),
                        ],
                    )
                )

            for text, bbox in blocks:
                tentative = sum(len(t) for t in current_texts) + len(text)
                if current_texts and tentative > max_chars:
                    flush()
                    # Solapamiento: arrastrar los últimos N bloques al nuevo chunk.
                    if overlap_blocks > 0:
                        keep_t = current_texts[-overlap_blocks:]
                        keep_b = current_boxes[-overlap_blocks:]
                    else:
                        keep_t, keep_b = [], []
                    current_texts = list(keep_t)
                    current_boxes = list(keep_b)
                current_texts.append(text)
                current_boxes.append(bbox)
            flush()

    return chunks

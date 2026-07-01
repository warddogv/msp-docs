"""Pipeline de ingesta de un PDF: render, chunking, embeddings y upsert a Pinecone."""
from __future__ import annotations

import json
import logging

from app.config import get_settings
from app.deps import get_supabase
from app.services import embeddings, pdf, storage, vectorstore

logger = logging.getLogger(__name__)


def process_document(document_id: str, pdf_bytes: bytes) -> None:
    """Procesa un documento ya registrado (status=processing) de extremo a extremo.

    Pensado para ejecutarse en background. Actualiza `documents.status` al terminar.
    """
    settings = get_settings()
    sb = get_supabase()
    try:
        # 1. Renderizar páginas a PNG y guardarlas en Storage + tabla document_pages.
        pages = pdf.render_pages(pdf_bytes, zoom=settings.page_render_zoom)
        page_image_paths: dict[int, str] = {}
        page_rows = []
        for p in pages:
            path = f"{document_id}/page-{p.page_number}.png"
            storage.upload_bytes(
                settings.supabase_bucket_pages, path, p.png_bytes, "image/png"
            )
            page_image_paths[p.page_number] = path
            page_rows.append(
                {
                    "document_id": document_id,
                    "page_number": p.page_number,
                    "image_path": path,
                    "width": p.width,
                    "height": p.height,
                }
            )
        if page_rows:
            sb.table("document_pages").insert(page_rows).execute()

        # 2. Extraer chunks con bbox normalizado.
        chunks = pdf.extract_chunks(pdf_bytes)
        if not chunks:
            raise ValueError("No se extrajo texto del PDF (¿es un PDF escaneado sin OCR?)")

        # 3. Embeddings.
        vectors = embeddings.embed_documents([c.text for c in chunks])

        # 4. Upsert a Pinecone con metadatos para la cita visual.
        chunks_meta = [
            {
                "page_number": c.page_number,
                # Pinecone no admite listas de números en metadatos: se guarda como
                # string JSON y se parsea al recuperar (ver chat._build_sources).
                "bbox": json.dumps(c.bbox),
                "page_image_path": page_image_paths.get(c.page_number, ""),
                "text": c.text[:1500],
            }
            for c in chunks
        ]
        vectorstore.upsert_chunks(document_id, vectors, chunks_meta)

        # 5. Marcar como listo.
        sb.table("documents").update(
            {"status": "ready", "page_count": len(pages), "error": None}
        ).eq("id", document_id).execute()
        logger.info("Documento %s procesado: %d páginas, %d chunks", document_id, len(pages), len(chunks))
    except Exception as exc:  # noqa: BLE001
        logger.exception("Error procesando documento %s", document_id)
        sb.table("documents").update(
            {"status": "error", "error": str(exc)[:500]}
        ).eq("id", document_id).execute()

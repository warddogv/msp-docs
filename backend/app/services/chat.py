"""RAG: recuperar chunks, generar respuesta con Gemini y construir las fuentes citadas."""
from __future__ import annotations

import json
import logging
import re

from app.config import get_settings
from app.deps import get_genai, get_supabase
from app.models import Source
from app.services import embeddings, storage, vectorstore

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Eres un asistente que responde preguntas SOLO con la información de los fragmentos "
    "de contexto proporcionados, extraídos de los manuales del producto. "
    "Si la respuesta no está en el contexto, dilo claramente. Responde en español, de forma "
    "clara y concisa. Cuando uses información de un fragmento, cítalo con su marcador entre "
    "corchetes, por ejemplo [1] o [2]. Cita todos los fragmentos que utilices."
)


def _build_context(matches: list[dict]) -> str:
    parts = []
    for i, m in enumerate(matches, start=1):
        meta = m["metadata"]
        parts.append(f"[{i}] (página {meta.get('page_number')}):\n{meta.get('text', '')}")
    return "\n\n".join(parts)


def _cited_indices(answer: str, n: int) -> set[int]:
    """Extrae los índices [k] citados por el modelo (1-indexados)."""
    found = {int(x) for x in re.findall(r"\[(\d+)\]", answer)}
    return {k for k in found if 1 <= k <= n}


def _document_titles(document_ids: set[str]) -> dict[str, str]:
    if not document_ids:
        return {}
    res = (
        get_supabase()
        .table("documents")
        .select("id,title")
        .in_("id", list(document_ids))
        .execute()
    )
    return {r["id"]: r["title"] for r in (res.data or [])}


def _build_sources(matches: list[dict], cited: set[int]) -> list[Source]:
    settings = get_settings()
    # Si el modelo citó fragmentos, mostramos solo esos; si no, mostramos todos.
    selected = [m for i, m in enumerate(matches, start=1) if i in cited] or matches
    titles = _document_titles({m["metadata"].get("document_id") for m in selected})
    sources: list[Source] = []
    for m in selected:
        meta = m["metadata"]
        doc_id = meta.get("document_id", "")
        raw_bbox = meta.get("bbox", "[0,0,0,0]")
        bbox = json.loads(raw_bbox) if isinstance(raw_bbox, str) else list(raw_bbox)
        try:
            page_image_url = storage.signed_url(
                settings.supabase_bucket_pages, meta.get("page_image_path", "")
            )
        except Exception:  # noqa: BLE001 - no perder la respuesta ya generada por un fallo secundario
            logger.exception(
                "No se pudo firmar la URL de la página para document_id=%s", doc_id
            )
            page_image_url = None
        sources.append(
            Source(
                document_id=doc_id,
                document_title=titles.get(doc_id),
                page_number=int(meta.get("page_number", 0)),
                bbox=[float(x) for x in bbox],
                page_image_url=page_image_url,
                snippet=(meta.get("text", "") or "")[:300],
            )
        )
    return sources


def answer_question(question: str, history: list[dict]) -> tuple[str, list[Source]]:
    """Genera una respuesta con sus fuentes. `history` = [{'role','content'}, ...]."""
    settings = get_settings()
    qvec = embeddings.embed_query(question)
    matches = vectorstore.query(qvec, top_k=settings.retrieval_top_k)

    if not matches:
        return (
            "No encuentro información sobre eso en los documentos disponibles.",
            [],
        )

    context = _build_context(matches)
    history_text = "\n".join(
        f"{h['role']}: {h['content']}" for h in history[-6:]
    )
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"--- Historial reciente ---\n{history_text or '(sin historial)'}\n\n"
        f"--- Contexto (fragmentos recuperados) ---\n{context}\n\n"
        f"--- Pregunta del usuario ---\n{question}\n\n"
        f"Respuesta (cita los fragmentos con [n]):"
    )

    genai = get_genai()
    model = genai.GenerativeModel(settings.gemini_chat_model)
    try:
        resp = model.generate_content(prompt)
        answer = (resp.text or "").strip()
    except Exception as exc:  # noqa: BLE001 - cuota, safety filters, red, etc.
        logger.exception("Fallo al generar respuesta con Gemini")
        raise RuntimeError(
            "No se pudo generar la respuesta en este momento. Inténtalo de nuevo."
        ) from exc
    if not answer:
        return (
            "No se pudo generar una respuesta (posiblemente bloqueada por los filtros "
            "de seguridad del modelo). Intenta reformular la pregunta.",
            [],
        )

    cited = _cited_indices(answer, len(matches))
    sources = _build_sources(matches, cited)
    return answer, sources

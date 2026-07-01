"""Wrapper sobre la API de embeddings de Gemini.

Usa `gemini-embedding-001`. Por defecto produce 3072 dims; al reducir la dimensión
(p. ej. 768) Google NO devuelve el vector normalizado, así que normalizamos L2 nosotros
cuando `embed_dim != 3072` (requisito para que la métrica cosine sea correcta).

Los documentos se embeben en LOTES (una sola petición por lote) para no agotar el límite
de peticiones por minuto (RPM) del free tier, que provoca errores 429 ResourceExhausted.
"""
from __future__ import annotations

import logging
import math
import time

from google.api_core.exceptions import ResourceExhausted
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.deps import get_genai

logger = logging.getLogger(__name__)

# Nº de textos por petición de embeddings (batchEmbedContents). Moderado para no
# exceder el límite de tokens por minuto (TPM) del free tier.
BATCH_SIZE = 32
# Pausa breve entre lotes para repartir la carga bajo el límite por minuto.
DELAY_BETWEEN_BATCHES = 1.5


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0:
        return vec
    return [x / norm for x in vec]


def _model_name() -> str:
    model = get_settings().gemini_embed_model
    return model if model.startswith("models/") else f"models/{model}"


# Reintenta específicamente ante 429 (RPM) con espera larga: el límite se reinicia cada minuto.
@retry(
    retry=retry_if_exception_type(ResourceExhausted),
    stop=stop_after_attempt(6),
    wait=wait_exponential(multiplier=5, min=5, max=70),
    reraise=True,
)
def _embed_batch(texts: list[str], task_type: str) -> list[list[float]]:
    genai = get_genai()
    settings = get_settings()
    res = genai.embed_content(
        model=_model_name(),
        content=texts,
        task_type=task_type,
        output_dimensionality=settings.embed_dim,
    )
    vectors = res["embedding"]
    # Con content en lista, la respuesta es una lista de vectores.
    if settings.embed_dim != 3072:
        vectors = [_normalize(v) for v in vectors]
    return vectors


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embeddings para chunks de documentos (indexación), en lotes."""
    out: list[list[float]] = []
    total = len(texts)
    for start in range(0, total, BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        out.extend(_embed_batch(batch, "RETRIEVAL_DOCUMENT"))
        logger.info("Embeddings: %d/%d", min(start + BATCH_SIZE, total), total)
        if start + BATCH_SIZE < total:
            time.sleep(DELAY_BETWEEN_BATCHES)
    return out


@retry(
    retry=retry_if_exception_type(ResourceExhausted),
    stop=stop_after_attempt(6),
    wait=wait_exponential(multiplier=5, min=5, max=70),
    reraise=True,
)
def embed_query(text: str) -> list[float]:
    """Embedding para una consulta del usuario."""
    genai = get_genai()
    settings = get_settings()
    res = genai.embed_content(
        model=_model_name(),
        content=text,
        task_type="RETRIEVAL_QUERY",
        output_dimensionality=settings.embed_dim,
    )
    vec = res["embedding"]
    if settings.embed_dim != 3072:
        vec = _normalize(vec)
    return vec

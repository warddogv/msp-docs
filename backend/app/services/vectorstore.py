"""Operaciones sobre Pinecone: upsert de chunks y consulta semántica."""
from __future__ import annotations

from app.config import get_settings
from app.deps import get_pinecone_index


def upsert_chunks(
    document_id: str,
    vectors: list[list[float]],
    chunks_meta: list[dict],
) -> None:
    """Sube los vectores de un documento. `chunks_meta` debe alinearse con `vectors`.

    Cada metadato incluye document_id, page_number, chunk_index, bbox, page_image_path, text.
    """
    settings = get_settings()
    index = get_pinecone_index()
    items = []
    for i, (vec, meta) in enumerate(zip(vectors, chunks_meta)):
        items.append(
            {
                "id": f"{document_id}:{i}",
                "values": vec,
                "metadata": {"document_id": document_id, "chunk_index": i, **meta},
            }
        )
    # Pinecone recomienda lotes de <=100 vectores.
    for start in range(0, len(items), 100):
        index.upsert(
            vectors=items[start : start + 100],
            namespace=settings.pinecone_namespace,
        )


def query(vector: list[float], top_k: int) -> list[dict]:
    """Devuelve los top_k matches con sus metadatos."""
    settings = get_settings()
    index = get_pinecone_index()
    res = index.query(
        vector=vector,
        top_k=top_k,
        include_metadata=True,
        namespace=settings.pinecone_namespace,
    )
    return [
        {"id": m["id"], "score": m["score"], "metadata": m.get("metadata", {})}
        for m in res.get("matches", [])
    ]


def delete_document(document_id: str) -> None:
    """Borra todos los vectores de un documento por prefijo de id."""
    settings = get_settings()
    index = get_pinecone_index()
    ids = [v for v in index.list(prefix=f"{document_id}:", namespace=settings.pinecone_namespace)]
    # index.list devuelve un generador de páginas (listas de ids) según versión.
    flat: list[str] = []
    for item in ids:
        if isinstance(item, list):
            flat.extend(item)
        else:
            flat.append(item)
    if flat:
        index.delete(ids=flat, namespace=settings.pinecone_namespace)

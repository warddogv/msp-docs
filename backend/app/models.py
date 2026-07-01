"""Esquemas Pydantic para request/response de la API."""
from datetime import datetime

from pydantic import BaseModel


# ── Documentos ──────────────────────────────────────────────────────────────
class DocumentOut(BaseModel):
    id: str
    title: str
    filename: str
    status: str
    page_count: int | None = None
    error: str | None = None
    created_at: datetime | None = None


# ── Fuentes / citas ─────────────────────────────────────────────────────────
class Source(BaseModel):
    document_id: str
    document_title: str | None = None
    page_number: int
    # bbox normalizado [x0, y0, x1, y1] en rango 0..1 respecto al tamaño de página
    bbox: list[float]
    page_image_url: str | None = None
    snippet: str


# ── Conversaciones / mensajes ───────────────────────────────────────────────
class ConversationOut(BaseModel):
    id: str
    title: str | None = None
    created_at: datetime | None = None


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: list[Source] = []
    created_at: datetime | None = None


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    conversation_id: str
    answer: str
    sources: list[Source] = []

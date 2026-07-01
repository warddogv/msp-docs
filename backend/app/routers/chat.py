"""Endpoints de conversaciones y mensajes (usuarios autenticados)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth import CurrentUser, get_current_user
from app.deps import get_supabase
from app.ratelimit import limiter
from app.models import (
    AskRequest,
    AskResponse,
    ConversationOut,
    MessageOut,
    Source,
)
from app.services import chat

router = APIRouter(prefix="/api", tags=["chat"])


def _own_conversation_or_404(conversation_id: str, user_id: str) -> dict:
    res = (
        get_supabase()
        .table("conversations")
        .select("*")
        .eq("id", conversation_id)
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    return res.data


@router.post("/conversations", response_model=ConversationOut)
def create_conversation(user: CurrentUser = Depends(get_current_user)) -> ConversationOut:
    cid = str(uuid.uuid4())
    res = (
        get_supabase()
        .table("conversations")
        .insert({"id": cid, "user_id": user.id, "title": "Nueva conversación"})
        .execute()
    )
    return ConversationOut(**res.data[0])


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(user: CurrentUser = Depends(get_current_user)) -> list[ConversationOut]:
    res = (
        get_supabase()
        .table("conversations")
        .select("*")
        .eq("user_id", user.id)
        .order("created_at", desc=True)
        .execute()
    )
    return [ConversationOut(**r) for r in (res.data or [])]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: str, user: CurrentUser = Depends(get_current_user)
) -> list[MessageOut]:
    _own_conversation_or_404(conversation_id, user.id)
    res = (
        get_supabase()
        .table("messages")
        .select("*")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .execute()
    )
    out = []
    for r in res.data or []:
        out.append(
            MessageOut(
                id=r["id"],
                role=r["role"],
                content=r["content"],
                sources=[Source(**s) for s in (r.get("sources") or [])],
                created_at=r.get("created_at"),
            )
        )
    return out


@router.post("/conversations/{conversation_id}/messages", response_model=AskResponse)
@limiter.limit("20/minute")
def ask(
    request: Request,
    conversation_id: str,
    body: AskRequest,
    user: CurrentUser = Depends(get_current_user),
) -> AskResponse:
    conv = _own_conversation_or_404(conversation_id, user.id)
    sb = get_supabase()
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="La pregunta está vacía")

    # Historial previo para dar contexto conversacional.
    prev = (
        sb.table("messages")
        .select("role,content")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .execute()
    )
    history = prev.data or []

    # Guardar mensaje del usuario.
    sb.table("messages").insert(
        {"conversation_id": conversation_id, "role": "user", "content": question}
    ).execute()

    # Generar respuesta + fuentes.
    try:
        answer, sources = chat.answer_question(question, history)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Guardar mensaje del asistente con sus fuentes.
    sb.table("messages").insert(
        {
            "conversation_id": conversation_id,
            "role": "assistant",
            "content": answer,
            "sources": [s.model_dump() for s in sources],
        }
    ).execute()

    # Si es el primer intercambio, usar la pregunta como título.
    if conv.get("title") in (None, "", "Nueva conversación"):
        sb.table("conversations").update({"title": question[:60]}).eq(
            "id", conversation_id
        ).execute()

    return AskResponse(conversation_id=conversation_id, answer=answer, sources=sources)

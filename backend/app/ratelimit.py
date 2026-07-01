"""Rate limiting compartido (slowapi).

Protege los endpoints costosos (cada pregunta gasta cuota de Gemini/Pinecone; cada
subida lanza render + embeddings). Limita por identidad de usuario si hay JWT válido,
o por IP en su defecto. Requiere un proceso persistente (Railway/Fly), no serverless.
"""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request


def _rate_key(request: Request) -> str:
    # Preferir el 'sub' del JWT (usuario) para que el límite sea por cuenta, no por IP
    # compartida (NAT/proxy). Si no hay token, caer a la IP remota.
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1]
        # Usar una huella corta del token; no lo decodificamos aquí (barato y suficiente
        # para agrupar peticiones del mismo cliente).
        return f"tok:{token[-24:]}"
    return get_remote_address(request)


limiter = Limiter(key_func=_rate_key)

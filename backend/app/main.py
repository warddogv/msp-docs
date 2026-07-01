"""Punto de entrada de la API FastAPI."""
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.auth import CurrentUser, get_current_user
from app.config import get_settings
from app.ratelimit import limiter
from app.routers import chat, documents

logging.basicConfig(level=logging.INFO)

settings = get_settings()
app = FastAPI(title="MSP Docs Assistant", version="1.0.0")

# Rate limiting (protege endpoints costosos; ver app/ratelimit.py).
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Cabeceras de seguridad estándar en todas las respuestas.

    Es una API JSON detrás de HTTPS (Render/proxy TLS); estas cabeceras protegen
    frente a sniffing de MIME, clickjacking, referrer leaking y fuerzan HTTPS.
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    # La API no sirve HTML; una CSP restrictiva evita cualquier ejecución embebida.
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/me")
def me(user: CurrentUser = Depends(get_current_user)) -> dict:
    """Devuelve el usuario actual y si es admin (para que el frontend decida la UI)."""
    return {"id": user.id, "email": user.email, "is_admin": user.is_admin}

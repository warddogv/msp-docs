"""Autenticación: verificación del JWT de Supabase y comprobación de admin.

Soporta los dos esquemas de firma de Supabase:
  - Asimétrico (RS256/ES256): se valida con las claves públicas del proyecto (JWKS),
    expuestas en {SUPABASE_URL}/auth/v1/.well-known/jwks.json. Es el esquema nuevo.
  - Simétrico (HS256): se valida con el "JWT Secret" del proyecto (esquema clásico).
El algoritmo del token (cabecera `alg`) decide qué ruta se usa.
"""
import logging
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, Header, HTTPException, status
from jwt import PyJWKClient

from app.config import get_settings
from app.deps import get_supabase

logger = logging.getLogger(__name__)


@dataclass
class CurrentUser:
    id: str
    email: str | None
    is_admin: bool = False


@lru_cache
def _jwk_client() -> PyJWKClient:
    url = get_settings().supabase_url.rstrip("/")
    return PyJWKClient(f"{url}/auth/v1/.well-known/jwks.json")


def _decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token malformado"
        ) from exc

    alg = header.get("alg", "")
    try:
        if alg == "HS256":
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.supabase_jwt_audience,
            )
        # Asimétrico: obtener la clave pública correspondiente del JWKS.
        signing_key = _jwk_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
        )
    except jwt.PyJWTError as exc:  # firma inválida, expirado, audience, etc.
        logger.info("Rechazo de token JWT: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido o expirado"
        ) from exc


def get_current_user(authorization: str | None = Header(default=None)) -> CurrentUser:
    """Valida el header `Authorization: Bearer <jwt>` y resuelve el usuario."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Falta el header Authorization Bearer",
        )
    token = authorization.split(" ", 1)[1].strip()
    payload = _decode_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sin 'sub'"
        )

    # Resolver is_admin desde la tabla profiles (fuente de verdad en el backend).
    is_admin = False
    try:
        res = (
            get_supabase()
            .table("profiles")
            .select("is_admin")
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
        if res.data:
            is_admin = bool(res.data.get("is_admin"))
    except Exception:  # noqa: BLE001 - si falla, se asume no-admin (fail-safe)
        logger.exception("No se pudo resolver is_admin para user_id=%s", user_id)
        is_admin = False

    return CurrentUser(id=user_id, email=payload.get("email"), is_admin=is_admin)


def require_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requieren permisos de administrador",
        )
    return user

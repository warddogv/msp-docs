"""Helpers de Supabase Storage: subida y URLs firmadas."""
from __future__ import annotations

from app.config import get_settings
from app.deps import get_supabase


def upload_bytes(bucket: str, path: str, data: bytes, content_type: str) -> str:
    """Sube bytes a un bucket (upsert) y devuelve el path almacenado."""
    sb = get_supabase()
    sb.storage.from_(bucket).upload(
        path=path,
        file=data,
        file_options={"content-type": content_type, "upsert": "true"},
    )
    return path


def signed_url(bucket: str, path: str, expires_in: int = 3600) -> str | None:
    """Genera una URL firmada para acceder a un objeto privado."""
    if not path:
        return None
    sb = get_supabase()
    res = sb.storage.from_(bucket).create_signed_url(path, expires_in)
    return res.get("signedURL") or res.get("signedUrl")


def remove(bucket: str, paths: list[str]) -> None:
    if paths:
        get_supabase().storage.from_(bucket).remove(paths)

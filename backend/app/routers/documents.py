"""Endpoints de administración de documentos (solo admin)."""
import logging
import re
import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)

from app.auth import CurrentUser, require_admin
from app.config import get_settings
from app.deps import get_supabase
from app.models import DocumentOut
from app.ratelimit import limiter
from app.services import ingest, storage, vectorstore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

# Límite de tamaño de subida (bytes) para evitar agotamiento de memoria (DoS):
# el archivo se lee entero en RAM antes de procesarlo.
_MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def _sanitize_filename(filename: str | None) -> str:
    """Evita path traversal: descarta separadores de ruta y caracteres no seguros.

    `file.filename` viene del cliente y no debe usarse tal cual para construir
    rutas de Storage (podría contener `../`, rutas absolutas, etc.).
    """
    name = (filename or "documento.pdf").strip()
    # Quedarnos solo con el último componente de ruta, por si viene con separadores.
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = _SAFE_FILENAME_RE.sub("_", name).strip("._") or "documento.pdf"
    return name[:200]


@router.post("", response_model=DocumentOut)
@limiter.limit("10/minute")
async def upload_document(
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    _: CurrentUser = Depends(require_admin),
) -> DocumentOut:
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=400, detail="Solo se admiten archivos PDF")
    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Archivo vacío")
    if len(pdf_bytes) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"El archivo supera el tamaño máximo de {_MAX_UPLOAD_BYTES // (1024 * 1024)} MB",
        )
    # Validación de tipo real: un PDF empieza por "%PDF-". `content_type` lo pone el
    # cliente y no es fiable.
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="El archivo no es un PDF válido")

    settings = get_settings()
    sb = get_supabase()
    document_id = str(uuid.uuid4())
    safe_filename = _sanitize_filename(file.filename)
    storage_path = f"{document_id}/{safe_filename}"
    try:
        storage.upload_bytes(
            settings.supabase_bucket_documents, storage_path, pdf_bytes, "application/pdf"
        )
    except Exception as exc:  # noqa: BLE001 - fallo de red/Storage
        logger.exception("Fallo al subir el archivo a Storage (document_id=%s)", document_id)
        raise HTTPException(
            status_code=502, detail="No se pudo subir el archivo a Storage"
        ) from exc

    try:
        sb.table("documents").insert(
            {
                "id": document_id,
                "title": title or (file.filename or "Documento"),
                "filename": file.filename,
                "storage_path": storage_path,
                "status": "processing",
            }
        ).execute()
    except Exception as exc:  # noqa: BLE001 - evitar dejar el archivo huérfano sin fila
        logger.exception("Fallo al registrar el documento (document_id=%s)", document_id)
        storage.remove(settings.supabase_bucket_documents, [storage_path])
        raise HTTPException(
            status_code=502, detail="No se pudo registrar el documento"
        ) from exc

    # Procesado en background para no bloquear la respuesta.
    background.add_task(ingest.process_document, document_id, pdf_bytes)

    return DocumentOut(
        id=document_id,
        title=title or (file.filename or "Documento"),
        filename=file.filename or "",
        status="processing",
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(_: CurrentUser = Depends(require_admin)) -> list[DocumentOut]:
    res = (
        get_supabase()
        .table("documents")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )
    return [DocumentOut(**r) for r in (res.data or [])]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, _: CurrentUser = Depends(require_admin)) -> DocumentOut:
    res = (
        get_supabase()
        .table("documents")
        .select("*")
        .eq("id", document_id)
        .maybe_single()
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return DocumentOut(**res.data)


@router.delete("/{document_id}")
def delete_document(document_id: str, _: CurrentUser = Depends(require_admin)) -> dict:
    settings = get_settings()
    sb = get_supabase()

    # Vectores de Pinecone.
    vectorstore.delete_document(document_id)

    # Imágenes de página en Storage.
    pages = (
        sb.table("document_pages")
        .select("image_path")
        .eq("document_id", document_id)
        .execute()
    )
    page_paths = [p["image_path"] for p in (pages.data or []) if p.get("image_path")]
    storage.remove(settings.supabase_bucket_pages, page_paths)

    # PDF original.
    doc = (
        sb.table("documents")
        .select("storage_path")
        .eq("id", document_id)
        .maybe_single()
        .execute()
    )
    if doc.data and doc.data.get("storage_path"):
        storage.remove(settings.supabase_bucket_documents, [doc.data["storage_path"]])

    # Filas en DB (document_pages se borra por ON DELETE CASCADE).
    sb.table("documents").delete().eq("id", document_id).execute()
    return {"deleted": document_id}

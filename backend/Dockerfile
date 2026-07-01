# Imagen del backend FastAPI. Válida para Railway, Fly.io, Render o cualquier host
# que ejecute contenedores. Python 3.12 (las wheels de PyMuPDF/pinecone/pydantic-core
# existen para 3.12; NO usar 3.13/3.14).
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Dependencias primero (mejor cacheo de capas).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código de la aplicación (NO se copia .env: los secretos los inyecta la plataforma).
COPY app ./app

EXPOSE 8000

# Railway/Render inyectan $PORT; Fly usa el internal_port de fly.toml (8000).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

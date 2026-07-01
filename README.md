# Asistente de documentos (RAG con referencia visual del PDF)

Aplicación web donde los clientes, tras autenticarse (Google o email/contraseña), pueden
preguntar en lenguaje natural sobre los documentos (manuales en PDF) que el administrador
sube. Las respuestas se generan con **Gemini** sobre los fragmentos recuperados de una base
de datos vectorial (**Pinecone**), e incluyen la **referencia visual exacta**: la imagen de
la página de origen con la zona del fragmento **resaltada**.

- **Backend:** Python + FastAPI · **Frontend:** React + Vite + Tailwind
- **Auth + DB + Storage:** Supabase · **LLM y embeddings:** Gemini · **Vectores:** Pinecone

## Arquitectura

```
React (supabase-js, JWT) → FastAPI → Pinecone (vectores)
                                   → Gemini (embeddings + chat)
                                   → Supabase (Postgres, Storage, verificación JWT)
```

- El frontend autentica con Supabase y envía el JWT en `Authorization: Bearer`.
- FastAPI verifica el JWT (secreto del proyecto) y resuelve `user_id` / `is_admin`.
- **Ingesta (admin):** se renderiza cada página del PDF a PNG (PyMuPDF) y se extraen chunks
  con su *bounding box* normalizado; los embeddings (Gemini) se guardan en Pinecone con
  `page_number` + `bbox` + ruta de la imagen.
- **Consulta:** se recupera el top-k de Pinecone, Gemini responde citando `[n]`, y el backend
  devuelve las fuentes (imagen de página firmada + bbox) que el frontend resalta.

## Puesta en marcha

### 1. Supabase
1. Crea un proyecto en [supabase.com](https://supabase.com).
2. En **SQL Editor**, ejecuta [`supabase/schema.sql`](supabase/schema.sql) (crea tablas, RLS,
   trigger de `profiles` y los buckets `documents` y `pages`).
3. En **Authentication → Providers**, habilita **Email** y **Google** (configura el OAuth de
   Google con `…/auth/v1/callback` como redirect).
4. Marca tu usuario como admin tras registrarte una vez:
   ```sql
   update public.profiles set is_admin = true where email = 'tu-email@gmail.com';
   ```

### 2. Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env                            # y rellena los valores
uvicorn app.main:app --reload --port 8000
```
Variables en `.env`: claves de Supabase (URL, service role, JWT secret), `GEMINI_API_KEY`,
`PINECONE_API_KEY` y nombre de índice. El índice de Pinecone se crea automáticamente si no
existe. Los embeddings usan `gemini-embedding-001` con dimensión de salida 768 (se normalizan
L2 en el backend, requisito de Google al reducir la dimensión nativa de 3072).

> Requiere Python 3.11–3.12 (PyMuPDF, Pinecone, pydantic-core, etc. no tienen wheels para
> 3.14 todavía y fallarían al compilar). Crea el venv con `py -3.12 -m venv .venv`.

### 3. Frontend
```bash
cd frontend
npm install
copy .env.example .env                            # VITE_SUPABASE_URL / ANON_KEY / API_BASE_URL
npm run dev
```
Abre http://localhost:5173.

## Uso
1. Inicia sesión. Como admin verás "Administrar documentos": sube un PDF y espera a que su
   estado pase de `processing` a `ready`.
2. En el chat, haz una pregunta. La respuesta incluirá chips de fuentes; al pulsarlos se abre
   la imagen de la página con el fragmento exacto resaltado.

## Tests
```bash
cd backend
.venv\Scripts\activate
pytest -q
```
Cubren la normalización de bbox / chunking (`tests/test_pdf.py`) y el mapeo de citas
(`tests/test_chat_citations.py`).

## Estructura
- `backend/app/services/pdf.py` — render de páginas y extracción de chunks con bbox.
- `backend/app/services/ingest.py` — pipeline de ingesta.
- `backend/app/services/chat.py` — RAG y construcción de fuentes citadas.
- `frontend/src/components/SourceViewer.tsx` — overlay del bbox sobre la imagen de página.

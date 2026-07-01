# Despliegue a producción

Arquitectura de despliegue:
- **Frontend (Vite/React)** → **Vercel** (estático).
- **Backend (FastAPI)** → **Fly.io** o **Railway** (contenedor persistente; la ingesta en
  segundo plano y PyMuPDF necesitan un proceso que no muera tras la respuesta).

> Orden recomendado: **1)** desplegar backend y obtener su URL → **2)** desplegar frontend
> con esa URL → **3)** fijar `CORS_ORIGINS` del backend con la URL de Vercel → **4)** añadir
> la URL de Vercel en Supabase Auth.

---

## 1. Backend en Fly.io

Artefactos ya incluidos: `backend/Dockerfile`, `backend/.dockerignore`, `backend/fly.toml`.

```bash
# Instalar la CLI (una vez)
#   Windows (PowerShell):  iwr https://fly.io/install.ps1 -useb | iex
cd backend
fly auth login            # o export FLY_API_TOKEN=... para modo no interactivo
fly launch --no-deploy    # crea la app usando fly.toml (elige nombre/region)
```

Configura las variables de entorno (secretos) — NO se copian en la imagen:

```bash
fly secrets set \
  SUPABASE_URL="https://nyzspmsddqwzaxmdjuzd.supabase.co" \
  SUPABASE_SERVICE_ROLE_KEY="sb_secret_..." \
  SUPABASE_JWT_SECRET="" \
  GEMINI_API_KEY="AQ...." \
  GEMINI_CHAT_MODEL="gemini-2.5-flash" \
  GEMINI_EMBED_MODEL="gemini-embedding-001" \
  EMBED_DIM="768" \
  PINECONE_API_KEY="pcsk_..." \
  PINECONE_INDEX="msp-docs" \
  PINECONE_CLOUD="aws" \
  PINECONE_REGION="us-east-1" \
  PINECONE_NAMESPACE="shared" \
  CORS_ORIGINS="https://TU-APP.vercel.app"

fly deploy
```

La URL del backend será `https://<nombre-app>.fly.dev`. Compruébalo: `curl https://<app>.fly.dev/api/health` → `{"status":"ok"}`.

### Alternativa: Railway
Railway detecta el `Dockerfile` automáticamente.
```bash
npm i -g @railway/cli
cd backend
railway login            # o RAILWAY_TOKEN=... para no interactivo
railway init
railway up               # construye y despliega el Dockerfile
```
Define las mismas variables en el dashboard de Railway (o `railway variables set KEY=val`).
Railway inyecta `$PORT` automáticamente (el Dockerfile ya lo usa).

---

## 2. Frontend en Vercel

Artefacto ya incluido: `frontend/vercel.json` (framework Vite + fallback SPA para react-router).

```bash
cd frontend
npm i -g vercel           # o usa: npx vercel
vercel login              # o export VERCEL_TOKEN=... para no interactivo
vercel link               # crea/enlaza el proyecto
```

Define las variables de entorno de producción (apuntando al backend ya desplegado):

```bash
vercel env add VITE_SUPABASE_URL production
#   -> https://nyzspmsddqwzaxmdjuzd.supabase.co
vercel env add VITE_SUPABASE_ANON_KEY production
#   -> sb_publishable_DObXBRGc2jCPSR9xRY1w8g_tZd70rM2
vercel env add VITE_API_BASE_URL production
#   -> https://TU-APP.fly.dev   (URL del backend)

vercel --prod             # build + deploy de producción
```

La URL del frontend será `https://TU-APP.vercel.app`.

---

## 3. Enlazar backend ↔ frontend (CORS)

Una vez tengas la URL real de Vercel, fija el origen permitido en el backend y redepliega:

```bash
# Fly
fly secrets set CORS_ORIGINS="https://TU-APP.vercel.app"   # redepliega solo
# Railway
railway variables set CORS_ORIGINS="https://TU-APP.vercel.app"
```

Para varios orígenes (p. ej. dominio propio + *.vercel.app de preview), sepáralos por coma.

---

## 4. Supabase Auth (importante)

En el dashboard de Supabase → **Authentication → URL Configuration**:
- **Site URL**: `https://TU-APP.vercel.app`
- **Redirect URLs**: añade `https://TU-APP.vercel.app/**`

Sin esto, el login por Google/OAuth redirige mal en producción. El login por email/contraseña
funciona igualmente, pero conviene configurarlo.

Para habilitar **Google**: Authentication → Providers → Google, con las credenciales OAuth de
Google Cloud (Client ID/Secret) y el callback `https://nyzspmsddqwzaxmdjuzd.supabase.co/auth/v1/callback`.

---

## 5. Verificación post-deploy
1. `curl https://TU-APP.fly.dev/api/health` → `{"status":"ok"}`.
2. Abre `https://TU-APP.vercel.app`, inicia sesión, y comprueba que el chat responde
   (confirma que no hay error de CORS en la consola del navegador).
3. Como admin, sube un PDF y verifica que pasa a `ready` y que la cita visual funciona.

## Notas
- **Free tier de Gemini**: los límites por minuto/día pueden ralentizar la ingesta de PDFs
  grandes. Para producción real, considera habilitar facturación en Google AI Studio.
- **Rate limiting**: activo en `/api/documents` (10/min) y en preguntas (20/min) por
  cliente. Vive en memoria del proceso; si escalas a varias instancias, usa un store externo.
- **Secretos**: `backend/.env` y `frontend/.env` están gitignored y NO se despliegan; las
  plataformas inyectan las variables. Nunca subas esos archivos a un repositorio.

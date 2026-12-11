# Research Nexus – Explore and Research Assistant

**Research Nexus** is a full-stack Generative AI academic literature platform built for B.Tech Computer Science Engineering evaluation. Powered by **React 19 + Vite**, **Python FastAPI + Uvicorn**, **SQLite3**, **Groq Cloud API**, **Hugging Face Sentence Transformers (`all-MiniLM-L6-v2`)**, and **ChromaDB**, it provides personal authenticated workspaces, PDF text extraction & vector indexing, five selectable prompt engineering techniques, real 6-metric AI & RAG evaluation, 10-dimension multi-paper comparison, research notes, and PDF/TXT exports.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 6, React Router 7, Tailwind CSS 4, Lucide Icons, `react-markdown`, `remark-gfm`, Jest, React Testing Library, ESLint 9 |
| **Backend** | Python 3.12, FastAPI 0.165, Uvicorn 0.55, Pydantic v2, Swagger UI / OpenAPI 3.1, Ruff, Pytest, `httpx` |
| **Database** | SQLite3 (users, user_sessions, papers, citations, research_history, activities, evaluations, comparisons, saved_summaries, research_findings, research_notes) |
| **Generative AI** | Groq Cloud API (official Python `groq` SDK) + 5 Prompt Engineering Strategies |
| **Document Processing** | `pypdf` (page-by-page extraction, scanned/encrypted/corrupted PDF checks) + pure-Python multi-page PDF & TXT export |
| **Vector Store & Embeddings** | ChromaDB (user-isolated persistent cosine store), Hugging Face Sentence Transformers (`all-MiniLM-L6-v2`) |

---

## Project Structure

```text
Research-Nexus/
├── frontend/                  # React + Vite + Tailwind CSS workspace (16 views incl. Auth, Prompts, Evaluation, Compare, Workspace, Notes)
├── backend/                   # FastAPI REST API, Uvicorn ASGI server, SQLite3 schema, Groq AI, RAG, Auth, Evaluation, Notes & Export
├── docs/
│   ├── PROJECT_REPORT.md      # Comprehensive technical report, ER diagram & API specification
│   ├── PHASE4_ARCHITECTURE.md # PDF indexing & RAG pipeline notes
│   ├── DEMO_GUIDE_AND_VIVA.md # 19-step live demonstration workflow, sample queries & viva Q&A
│   └── sample_papers/         # Multi-page academic sample PDFs for testing & demonstration
├── .gitignore                 # Excludes .env secrets, venv, logs, node_modules, SQLite DBs, uploads, ChromaDB
└── README.md
```

---

## Running Locally

### 1. Backend (FastAPI + Uvicorn + SQLite3 + RAG + Groq)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # Add your GROQ_API_KEY and preferred GROQ_MODEL
.\.venv\Scripts\python.exe run.py
```

- **Backend API:** `http://127.0.0.1:5000`
- **Swagger UI:** `http://127.0.0.1:5000/docs`
- **ReDoc:** `http://127.0.0.1:5000/redoc`
- **OpenAPI JSON:** `http://127.0.0.1:5000/openapi.json`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev -- --port 5174
```

Open `http://localhost:5174` in your browser and create an account on `/register` (or sign in on `/login`).

### 3. Automated Testing & Code Quality Commands

```powershell
# Backend Pytest suite (39 tests) & Ruff linter
cd backend
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check app tests

# Frontend ESLint, Jest + React Testing Library, and Vite production build
cd ..\frontend
npx eslint src --max-warnings=0
npm test
npm run build
```

---

## Security & Privacy Highlights

- `GROQ_API_KEY` and `JINA_API_KEY` stay exclusively in gitignored `backend/.env` (locally) or Render Secret Environment Variables (in production) and are never exposed to React or `/api/health`.
- Passwords use per-user salted **PBKDF2-HMAC-SHA256** (`260,000` iterations) and opaque session tokens are stored as SHA-256 hashes in `user_sessions`.
- All workspace resources (papers, ChromaDB vectors, summaries, findings, notes, citations, comparisons, evaluations, and history) are isolated strictly per authenticated `user_id`.
- Centralized rotating logging (`backend/logs/research_nexus.log`) redacts Groq keys (`gsk_...`), Jina keys (`jina_...`), Bearer tokens, and password fields automatically.

---

## Free Cloud Deployment (GitHub + Render Free + Vercel)

A Render Blueprint is included at [render.yaml](render.yaml), Python is pinned in [backend/.python-version](backend/.python-version) (`3.12.14`), and Vercel SPA config is in [frontend/vercel.json](frontend/vercel.json).

> [!WARNING]
> **Ephemeral Demo Mode Limitation (Render Free):** Render's free web service uses an **ephemeral filesystem** (Persistent Disks require a paid plan) and **spins down after 15 minutes of inactivity**. Any registered accounts, SQLite3 data, uploaded PDFs, and ChromaDB vector indexes stored locally on Render Free will be wiped whenever the container sleeps, restarts, or redeploys. For permanent multi-day persistence later, connect external storage (e.g., Turso/Neon/Supabase Postgres + Cloudflare R2 + Qdrant/Chroma Cloud).

### Backend on Render Free (`Root Directory = backend`)
- **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt` *(excludes local `torch`/`sentence-transformers` so runtime RAM stays safely under Render Free's 512 MB limit)*
- **Start Command:** `uvicorn asgi:app --host 0.0.0.0 --port $PORT --workers 1`
- **Health Check Path:** `/api/health`
- **Required Env Vars:** `APP_SECRET_KEY`, `GROQ_API_KEY`, `GROQ_MODEL`, `EMBEDDING_PROVIDER=jina`, `JINA_API_KEY`, `JINA_EMBEDDING_MODEL=jina-embeddings-v3`, `JINA_EMBEDDING_DIMENSIONS=512`, `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`, `ALLOW_VITE_DEV_ORIGINS=0`, `LOG_DIR=stdout`.

### Frontend on Vercel (`Root Directory = frontend`)
- **Framework Preset:** `Vite` | **Build Command:** `npm run build` | **Output Directory:** `dist`
- **Env Var:** `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
LIVE LINK:https://research-nexus-six.vercel.app/

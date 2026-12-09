# Backend (FastAPI + Uvicorn)

This directory houses the Python **FastAPI** REST API (served via **Uvicorn**), SQLite3 database layer, Hugging Face Sentence Transformers embedding pipeline, ChromaDB vector store, and Groq Cloud Llama inference integration.

## Local Startup

```powershell
cd backend
.\.venv\Scripts\python.exe run.py
```

Or directly via Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m uvicorn asgi:app --host 127.0.0.1 --port 5000
```

Interactive API docs:
- Swagger UI: `http://127.0.0.1:5000/docs`
- ReDoc: `http://127.0.0.1:5000/redoc`
- OpenAPI JSON: `http://127.0.0.1:5000/openapi.json`

# Research Nexus – Explore and Research Assistant
## Comprehensive Technical Project Report

---

## 1. Abstract

Academic literature workflows are commonly fragmented across static PDF viewers, brittle keyword search, disconnected citation tools, and unconstrained generative chatbots prone to citation hallucination. **Research Nexus – Explore and Research Assistant** is a full-stack, multi-user Generative AI academic research platform built with **React.js (Vite + Tailwind CSS)**, **Python FastAPI + Uvicorn**, **Pydantic v2**, **SQLite3**, **Groq Cloud API**, **Hugging Face Sentence Transformers (`all-MiniLM-L6-v2`)**, and **ChromaDB**. The system extracts selectable text page-by-page from uploaded PDFs, indexes normalized 384-dimensional chunk embeddings per user in ChromaDB, supports five selectable prompt engineering strategies (**Zero-Shot, Few-Shot, Role-Based, Contextual, Structured**), evaluates RAG responses across six quantitative quality dimensions, compares 2–4 papers across 10 scholarly criteria, isolates private workspaces per authenticated user account, and exports research notes, summaries, findings, comparisons, and insights to printable PDF and TXT documents.

---

## 2. Problem Definition & Objectives

1. Eliminate brittle exact-substring PDF search with cross-document semantic vector passage retrieval.
2. Suppress hallucinated academic citations via similarity-thresholded RAG (`[Title, p. X]` citations) and honest retrieval-status disclosure.
3. Demonstrate and operationalize five distinct prompt engineering techniques (`Zero-Shot`, `Few-Shot`, `Role-Based`, `Contextual`, `Structured`) across core academic workflows.
4. Measure AI and RAG response quality transparently across six concrete metrics without fabricated scores.
5. Enable structured 10-dimension multi-paper comparisons, personal research notes, and formatted PDF/TXT exports inside strictly isolated authenticated researcher workspaces.

---

## 3. System Architecture

```mermaid
flowchart LR
    UI["React 19 + Vite SPA (Auth + 14 Protected Routes)"] -->|"Bearer Auth REST JSON / Multipart PDF"| API["FastAPI + Uvicorn + Pydantic v2"]
    API -->|"Auth Sessions, Metadata, Notes, Evals, Workspace"| DB[("SQLite3 Database (11 Tables)")]
    API -->|"Validated PDF Storage"| FS["Local Uploads Store"]
    API -->|"Page Extraction (pypdf)"| PDF["PDF & Chunking Service"]
    PDF -->|"900-char / 150-overlap Chunks"| EMB["SentenceTransformer (all-MiniLM-L6-v2)"]
    EMB -->|"User-Scoped 384-d Vectors"| VDB[("ChromaDB Persistent Store")]
    API -->|"Prompt Strategy + Context Passages"| GROQ["Groq Cloud API"]
    API -->|"PDF 1.4 / UTF-8 TXT"| EXP["Document Export Service"]
```

---

## 4. Database Schema & Entity-Relationship Diagram

The SQLite3 schema (`backend/app/database/schema.sql`) enforces `PRAGMA foreign_keys = ON`, non-destructive startup migrations (`db.py`), and `user_id` ownership isolation across 11 tables.

```mermaid
erDiagram
    USERS {
        INTEGER id PK
        TEXT full_name
        TEXT email
        TEXT institution
        TEXT password_hash
        TEXT created_at
    }
    USER_SESSIONS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT token_hash
        TEXT expires_at
        INTEGER revoked
        TEXT created_at
    }
    PAPERS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT title
        TEXT authors
        INTEGER publication_year
        TEXT abstract
        TEXT journal
        TEXT doi
        TEXT file_path
        TEXT upload_date
        TEXT extracted_text
        INTEGER page_count
        INTEGER chunk_count
        TEXT processing_status
        TEXT processing_message
        TEXT content_hash
    }
    CITATIONS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER paper_id FK
        TEXT citation_style
        TEXT citation_text
        TEXT created_at
    }
    EVALUATIONS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER paper_id FK
        TEXT question
        TEXT answer
        REAL answer_relevance
        REAL answer_correctness
        REAL context_relevance
        REAL faithfulness
        REAL retrieval_quality
        REAL source_support
        REAL overall_score
        TEXT created_at
    }
    COMPARISONS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT paper_ids_json
        TEXT paper_titles_json
        TEXT focus
        TEXT comparison_table_json
        TEXT overall_summary
        TEXT comparison_markdown
        TEXT created_at
    }
    SAVED_SUMMARIES {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER paper_id FK
        TEXT paper_title
        TEXT summary_mode
        TEXT summary_markdown
        TEXT created_at
    }
    RESEARCH_FINDINGS {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER paper_id FK
        TEXT title
        TEXT finding_text
        TEXT topic
        TEXT created_at
    }
    RESEARCH_NOTES {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER paper_id FK
        TEXT title
        TEXT content
        TEXT topic
        TEXT tags
        TEXT updated_at
    }
    RESEARCH_HISTORY {
        INTEGER id PK
        INTEGER user_id FK
        TEXT action
        TEXT description
        TEXT created_at
    }
    ACTIVITIES {
        INTEGER id PK
        INTEGER user_id FK
        TEXT activity_type
        TEXT description
        TEXT created_at
    }
    USERS ||--o{ USER_SESSIONS : "authenticates"
    USERS ||--o{ PAPERS : "owns"
    USERS ||--o{ CITATIONS : "owns"
    USERS ||--o{ EVALUATIONS : "owns"
    USERS ||--o{ COMPARISONS : "owns"
    USERS ||--o{ SAVED_SUMMARIES : "owns"
    USERS ||--o{ RESEARCH_FINDINGS : "owns"
    USERS ||--o{ RESEARCH_NOTES : "owns"
    USERS ||--o{ RESEARCH_HISTORY : "logs"
    USERS ||--o{ ACTIVITIES : "tracks"
    PAPERS ||--o{ CITATIONS : "referenced_by"
    PAPERS ||--o{ RESEARCH_NOTES : "attached_to"
```

---

## 5. FastAPI REST API Specification (40+ Endpoints & OpenAPI Docs)

Interactive Swagger UI (`/docs`), ReDoc (`/redoc`), and OpenAPI schema (`/openapi.json`) are generated automatically from Pydantic v2 models (`app/schemas.py`).

| Group | Method | Endpoint | Auth | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| Health | `GET` | `/api/health` | Public | SQLite connectivity, Groq status, embedding & Chroma stats |
| Auth | `POST` | `/api/auth/register` | Public | Register researcher account (PBKDF2-SHA256) & issue Bearer token |
| Auth | `POST` | `/api/auth/login` | Public | Verify credentials & issue session token |
| Auth | `POST` | `/api/auth/logout` | Bearer | Revoke active session token |
| Auth | `GET` | `/api/auth/me` | Bearer | Return authenticated researcher profile |
| Dashboard | `GET` | `/api/dashboard/stats` | Bearer | User-scoped library counts, storage KB, recent papers & activity |
| Papers | `GET`, `POST` | `/api/papers` | Bearer | List user papers (`q`, `year`) / create metadata record |
| Papers | `POST` | `/api/papers/upload` | Bearer | Upload `.pdf` (`%PDF-`, 16 MB limit), extract, chunk, index vectors |
| Papers | `POST` | `/api/papers/{id}/reindex` | Bearer | Retry or force PDF extraction & ChromaDB indexing |
| Papers | `GET`, `DELETE` | `/api/papers/{id}` | Bearer | Inspect or delete user paper across SQLite3, disk & ChromaDB |
| Citations | `GET`, `POST`, `DELETE` | `/api/citations`, `/api/citations/{id}` | Bearer | Manage user APA/IEEE/MLA/BibTeX citations |
| History | `GET`, `POST`, `DELETE` | `/api/history` | Bearer | List, log, or clear user research history |
| Discover & RAG | `GET` | `/api/discover` | Bearer | User-scoped semantic passages + filtered/sorted library search |
| Discover & RAG | `POST` | `/api/search/semantic` | Bearer | Direct ChromaDB similarity query scoped by `user_id` |
| Discover & RAG | `POST` | `/api/discover/recommend` | Bearer | Rank library papers & suggest AI exploration directions |
| Discover & RAG | `POST` | `/api/discover/insights` | Bearer | Separate verified library evidence from AI-identified research gaps |
| Comparison | `POST`, `GET`, `DELETE` | `/api/discover/compare`, `/api/discover/comparisons*` | Bearer | 10-dimension multi-paper comparison + saved comparison history |
| Generative AI | `GET` | `/api/ai/prompts`, `/api/ai/status` | Public | Five prompt engineering techniques, 4 academic roles & AI readiness |
| Generative AI | `POST` | `/api/ai/chat`, `/summarize`, `/explore-topic`, `/generate-questions`, `/literature-assistant` | Bearer | RAG Q&A, structured summarizer, topic mapping, question generation |
| Evaluation | `GET` | `/api/evaluations/metrics` | Public | Descriptions of all 6 RAG evaluation metrics |
| Evaluation | `GET`, `POST`, `DELETE` | `/api/evaluations`, `/run-rag`, `/{id}` | Bearer | Live RAG + hybrid embedding/LLM rubric evaluation & history |
| Workspace | `GET`, `POST`, `DELETE` | `/api/workspace/overview`, `/summaries*`, `/findings*` | Bearer | Personal saved summaries, research findings & counts |
| Notes | `GET`, `POST`, `PUT`, `DELETE` | `/api/notes`, `/api/notes/{id}` | Bearer | User-scoped research notes linked to papers, topics & tags |
| Export | `GET`, `POST` | `/api/export`, `/api/export/{type}/{id}` | Bearer | Multi-page PDF 1.4 & UTF-8 TXT document exports |

---

## 6. Prompt Engineering Techniques (5 Strategies)

Implemented in [prompt_service.py](../backend/app/services/prompt_service.py) and selectable across Research Assistant, Paper Summarizer, Topic Explorer, Question Generator, Research Gap Analysis, and `/prompts`:
1. **Zero-Shot Prompting (`zero_shot`):** Direct academic instructions minimizing token overhead.
2. **Few-Shot Prompting (`few_shot`):** Task-matched academic input/output exemplars guiding citation and analytical structure.
3. **Role-Based Prompting (`role_based`):** Configurable personas (`Research Assistant`, `Academic Researcher`, `Scientific Paper Reviewer`, `Research Methodology Expert`).
4. **Contextual Prompting (`contextual`):** Grounded synthesis over retrieved ChromaDB passages with `[Title, p. X]` citations.
5. **Structured Prompting (`structured`):** Enforced JSON keys, 7-section summary templates, and 10-dimension comparison tables.

---

## 7. AI Response & RAG Evaluation Framework

Implemented in [evaluation_service.py](../backend/app/services/evaluation_service.py) without hardcoded scores:
1. **Answer Relevance:** Cosine similarity between `question` and `answer` embeddings blended with rubric relevance scoring.
2. **Answer Correctness:** Alignment against supplied `reference_answer` (when given) and factual consistency rubric.
3. **Context Relevance:** Mean cosine similarity between `question` and retrieved context passages.
4. **Faithfulness:** Groundedness audit checking answer claims strictly against retrieved contexts (`0.0` when no context is supplied).
5. **Retrieval Quality:** Top-1 similarity, mean passage similarity, and top-k passage coverage.
6. **Source Support:** Explicit `[Title, p. X]` attribution checks combined with passage semantic grounding.

---

## 8. Quality, Security, Testing & Limitations

- **Backend Automated Verification:** `39 passed` (`pytest -v` with FastAPI `TestClient`) and `ruff check app tests` (`All checks passed!`).
- **Frontend Verification:** `npx eslint src --max-warnings=0` (`0` errors, `0` warnings), Jest + React Testing Library (`5 passed`), and Vite production build (`1924` modules).
- **Logging & Security:** Rotating logs in `backend/logs/research_nexus.log` with regex redaction of `gsk_...`, `Bearer ...`, and passwords; PBKDF2-SHA256 salted password hashes; strict per-user SQLite3 & ChromaDB isolation; `%PDF-` magic byte & 16 MB upload guards; Markdown `skipHtml` XSS sanitization.
- **Known Limitations:** Scanned image-only PDFs are flagged cleanly (`scanned_no_text`) without OCR; local SQLite3 + local ChromaDB target single-node academic deployments.

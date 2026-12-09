# Phase 4 Technical Architecture: PDF Processing, Embeddings, ChromaDB & RAG

## 1. End-to-End Ingestion & Retrieval Pipeline

```text
PDF Upload (POST /api/papers/upload)
   │
   ├── 1. Validation (backend/app/services/paper_service.py)
   │      • .pdf extension, %PDF- magic header, non-empty, <= 16 MB
   │      • Safe UUID-prefixed storage under backend/app/uploads/
   │
   ├── 2. PDF Text Extraction (backend/app/services/pdf_service.py)
   │      • Page-by-page extraction via pypdf
   │      • Cleans hyphenated line breaks & control characters
   │      • Detects scanned/image-only PDFs (status: scanned_no_text)
   │      • Rejects corrupted/encrypted PDFs cleanly (HTTP 400)
   │
   ├── 3. Overlapping Document Chunking (pdf_service.py)
   │      • Word-boundary chunks (CHUNK_SIZE=900, CHUNK_OVERLAP=150)
   │      • Preserves paper_id, title, page_number, chunk_index, content_hash
   │
   ├── 4. Hugging Face Sentence Transformers (embedding_service.py)
   │      • Centrally configured via EMBEDDING_MODEL (all-MiniLM-L6-v2)
   │      • Thread-safe lazy initialization & normalized embeddings
   │
   └── 5. Persistent ChromaDB + SQLite3 Sync (vector_service.py)
          • PersistentClient at backend/app/chroma_db (cosine space)
          • Deterministic chunk IDs + pre-upsert cleanup prevent duplicate indexing
          • SQLite3 papers table tracks extracted_text, page_count, chunk_count,
            processing_status, processing_message, and content_hash
          • DELETE /api/papers/<id> deletes SQLite3 row, PDF file, and ChromaDB vectors
```

## 2. Semantic Search & Retrieval-Augmented Generation (RAG)

- **Semantic Search (`GET /api/discover`, `POST /api/search/semantic`):**
  Embeds the user's query with `all-MiniLM-L6-v2`, retrieves the top-$k$ passages from ChromaDB, filters out orphaned vectors, enriches each result with SQLite3 paper metadata, and returns paper titles, page numbers, snippets, and relevance scores.
- **Source-Grounded AI Q&A (`POST /api/ai/chat`):**
  Retrieves relevant passages above `RAG_MIN_SIMILARITY` (`0.25`)—optionally scoped to a single `paper_id`—and injects them into the Groq prompt with strict grounding instructions (`[Title, p. X]` citations only). When no relevant passages exist in uploaded papers, the response explicitly states that and distinguishes general academic explanation from library evidence.
- **PDF Summarization (`POST /api/ai/summarize`):**
  Summarizes stored `extracted_text` when `paper_id` is selected, falls back to `abstract`, or returns a clear `400` notice for scanned/image-only PDFs without selectable text.

## 3. SQLite3 Non-Destructive Migrations

`backend/app/database/db.py` inspects `PRAGMA table_info(papers)` on startup and safely adds the Phase 4 columns (`extracted_text`, `page_count`, `chunk_count`, `processing_status`, `processing_message`, `content_hash`) without altering existing Phase 2/3 rows.

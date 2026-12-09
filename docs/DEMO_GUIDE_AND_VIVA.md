# Research Nexus – College Demonstration & Faculty Evaluation Guide

---

## 1. Startup Commands

### Terminal 1 – FastAPI Backend (`http://127.0.0.1:5000`)
```powershell
cd backend
.\.venv\Scripts\python.exe run.py
```

### Terminal 2 – React Frontend (`http://localhost:5174`)
```powershell
cd frontend
npm run dev -- --port 5174
```

Verify health & Swagger UI:
- Health JSON: `http://127.0.0.1:5000/api/health`
- Swagger UI: `http://127.0.0.1:5000/docs`

---

## 2. Sample Academic PDFs (`docs/sample_papers/`)

1. `sample_rag_citation_grounding.pdf` — *Source-Grounded RAG for Academic Literature* (2 pages: 900-char/150-overlap chunks, `18.4%` Top-5 recall@page improvement, `142 ms` CPU latency, unsupported claims `23.1% -> 2.4%`).
2. `sample_federated_healthcare_privacy.pdf` — *Differential Privacy in Cross-Hospital Federated Prediction* (2 pages: 7 hospitals, `epsilon = 2.0`, FedProx AUROC `0.861 vs 0.880`, `4.6%` rural clinic recall gap).
3. `sample_edge_transformer_quantization.pdf` — *Low-Bit Post-Training Quantization of Compact Transformers* (2 pages: INT4 weights, `1.5%` outlier FP16 retention, `3.1x` speedup, `71%` memory reduction).

---

## 3. Complete 19-Step Live Demonstration Workflow

1. **Register Account (`/register`):** Create User 1 (`A. Sharma`, `asharma@college.edu`, password `8+` chars).
2. **Sign In & Session (`/login` -> `/`):** Confirm redirect to Dashboard displaying Researcher Name and `0` items.
3. **Upload PDF 1 (`/upload`):** Upload `sample_rag_citation_grounding.pdf`; confirm `Search Ready` (`2 pages`, `4 searchable passages`).
4. **Verify Extraction & Indexing (`/library`):** Show `Search Ready` badge, metadata, and extracted full text status.
5. **Generate AI Summary & Save (`/summarizer`):** Select uploaded PDF -> **Generate Summary** -> click **Save to Workspace**.
6. **RAG Question Answering (`/assistant`):** Ask `"What improvement in Top-5 recall@page did overlapping 900-character chunks achieve, and what was the mean CPU latency?"` -> highlight `[Title, p. 2]` citation (`18.4%`, `142 ms`) and `Referenced Library Passages`.
7. **Demonstrate Five Prompt Techniques (`/prompts` & `/assistant`):** Show all 5 techniques on `/prompts` (**Zero-Shot**, **Few-Shot**, **Role-Based**, **Contextual**, **Structured**) and run a Role-Based query as **Scientific Paper Reviewer**.
8. **AI & RAG Evaluation (`/evaluation`):** Click **Evaluate Response** from Assistant (or **Run RAG & Evaluate**) -> show all 6 metric scores (`Answer Relevance`, `Answer Correctness`, `Context Relevance`, `Faithfulness`, `Retrieval Quality`, `Source Support`) and SQLite evaluation history.
9. **Upload PDF 2 & Compare Papers (`/compare`):** Upload `sample_federated_healthcare_privacy.pdf`, select both papers on `/compare`, and display the **10-dimension comparison matrix**, overall summary, and RAG source references.
10. **Generate Research Questions (`/assistant` -> Question Generator mode):** Generate 5 structured research questions for `"Federated Learning Privacy"`.
11. **Explore Research Gaps (`/discover` -> Concepts & Research Gaps tab):** Separate **Verified Evidence from Uploaded Papers** from **AI-Identified Research Gaps**.
12. **Create, Edit & Search Notes (`/notes`):** Create a note linked to a paper, edit its topic/title, search by keyword, and verify filtering.
13. **Save Research Findings (`/workspace`):** Add a finding in Personal Research Workspace and verify saved summary & finding counters.
14. **Export Summaries, Notes & Comparisons (`PDF` & `TXT`):** Click **PDF** and **TXT** export buttons on `/notes`, `/summarizer`, and `/compare`.
15. **Verify History (`/history`):** Confirm chronological activity logs reflect uploads, AI queries, evaluations, comparisons, and notes.
16. **Sign Out (`TopBar` -> Sign Out):** Confirm protected routes redirect cleanly to `/login`.
17. **Log Back In (`/login`):** Confirm saved papers, summaries, findings, notes, citations, comparisons, and evaluations persist cleanly.
18. **Multi-User Isolation Check:** Register User 2 (`bob@college.edu`) and confirm User 2 starts with an empty library, empty semantic search, empty workspace, and empty notes—zero cross-user data leakage!
19. **Swagger UI Inspection (`/docs`):** Show faculty interactive OpenAPI 3.1 documentation for all endpoints and Pydantic schemas.

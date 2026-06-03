# Enterprise RAG Intelligence Platform

A production-grade, secure Retrieval-Augmented Generation (RAG) system for enterprise data.
100% free to run — powered by **Gemini Free API** + **ChromaDB** (local) + **FastAPI**.

---

## Quick Start

### 1. Clone / set up the folder
```bash
cd "Enterprise RAG Intelligence"
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Set your Gemini API key
```bash
cp .env.example .env
# Edit .env and paste your GEMINI_API_KEY
# Get a free key at: https://aistudio.google.com/app/apikey
```

### 3. Run the ingestion pipeline (one time)
```bash
python scripts/ingest.py
```
This parses all files in `data/raw/`, chunks them, embeds with Gemini, and stores in ChromaDB.

### 4. Start the API server
```bash
uvicorn src.api.main:app --reload --port 8000
```

### 5. Open Swagger UI
Navigate to: http://localhost:8000/docs

---

## Test the System

### Login as different roles
```bash
# Finance user
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"user_id": "U001", "password": "finance123"}'

# Admin user
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"user_id": "U004", "password": "admin123"}'
```

### Query (replace TOKEN with the access_token from login)
```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "What was our Q3 revenue performance?", "top_k": 5}'
```

### Test RBAC — HR user trying to access finance data
```bash
# Login as HR (U002 / hr123), then query finance data
# Response should return rbac_filtered_count > 0 and no finance sources
```

---

## User Accounts (Test Data)

| User ID | Name          | Role        | Password     | Access                        |
|---------|---------------|-------------|--------------|-------------------------------|
| U001    | Alice Chen    | finance     | finance123   | Finance docs + CSVs           |
| U002    | Bob Kumar     | hr          | hr123        | HR docs                       |
| U003    | Carol Smith   | engineering | eng123       | Engineering docs + Logs       |
| U004    | David Park    | admin       | admin123     | ALL sources                   |
| U005    | Eva Martinez  | analyst     | analyst123   | Finance CSV + Operations + Eng|
| U006    | Frank Wilson  | legal       | legal123     | Compliance + HR docs          |

---

## Architecture

See `claude/HLD.md` for the High Level Design and `claude/LLD.md` for the Low Level Design.
See `claude/TRADEOFFS.md` for technology decision rationale.

### 8-Zone Architecture
```
Client → API Gateway → RBAC Layer → Query Intelligence (Gemini Flash)
      → Retrieval Engine (Semantic + BM25 + RRF) → RBAC Filter
      → Generation (Gemini Flash) → Structured Response
```

---

## Folder Structure

```
├── claude/          HLD, LLD, TRADEOFFS docs
├── data/
│   ├── raw/         Synthetic enterprise data (finance, hr, engineering, etc.)
│   ├── users.json   User accounts and roles
│   └── access_policies.json  RBAC policies
├── src/
│   ├── api/         FastAPI routes, middleware, schemas
│   ├── rbac/        Permission engine + chunk filter
│   ├── query/       Gemini-powered intent classifier + router
│   ├── retrieval/   Semantic + BM25 + RRF merger + orchestrator
│   ├── generation/  Context builder + Gemini generator + formatter
│   ├── ingestion/   Parsers, chunker, tagger, embedder
│   ├── vector_store/ ChromaDB client + writer
│   └── utils/       Config, auth (JWT), audit logger
├── scripts/
│   └── ingest.py    Run ingestion pipeline
├── chroma_db/       ChromaDB persistent storage (auto-created)
├── audit_log.jsonl  Query audit trail (auto-created)
└── requirements.txt
```

---

## Tech Stack (100% Free)

| Component | Technology |
|---|---|
| LLM — Generation | Gemini 1.5 Flash (free tier) |
| LLM — Query Routing | Gemini 2.0 Flash (free tier) |
| Embeddings | Gemini text-embedding-004 (free tier) |
| Vector Store | ChromaDB (local, open source) |
| Keyword Search | BM25 via rank-bm25 |
| API | FastAPI + Uvicorn |
| Auth | JWT (PyJWT) |
| Validation | Pydantic v2 |

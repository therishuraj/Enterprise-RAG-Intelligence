# High Level Design (HLD)
# Enterprise RAG Intelligence Platform

---

## 1. System Overview

The Enterprise RAG Intelligence Platform is a secure, context-aware Retrieval-Augmented Generation
system that enables employees to query heterogeneous enterprise data silos using natural language.
The system enforces Role-Based Access Control (RBAC) at two layers — before retrieval (collection
level) and after retrieval (chunk level) — ensuring employees only see data they are authorized to
access. All responses are grounded in retrieved context, cite their sources, and include confidence
indicators to minimize hallucinations.

---

## 2. Architecture Overview — 8 Zones

```
╔══════════════════════════════════════════════════════════════════════╗
║           ENTERPRISE RAG INTELLIGENCE PLATFORM                       ║
║           Stack: Gemini Free API + ChromaDB + FastAPI                ║
╚══════════════════════════════════════════════════════════════════════╝

ZONE 0 — CLIENT LAYER
┌────────────┐   ┌────────────┐   ┌────────────┐
│  Web UI    │   │  CLI       │   │  Admin     │
│  Chat      │   │  Terminal  │   │  Dashboard │
└─────┬──────┘   └─────┬──────┘   └─────┬──────┘
      └────────────────┼─────────────────┘
                       │ HTTPS + JWT
                       ▼
ZONE 1 — API GATEWAY (FastAPI)
┌──────────────────────────────────────────────┐
│  Rate Limiter → Validator → JWT Middleware   │
│  Routes: /query  /login  /ingest  /health    │
└──────────────────────┬───────────────────────┘
                       │ {query, user_id, role}
                       ▼
ZONE 2 — RBAC LAYER
┌──────────────────────────────────────────────┐
│  Identity Store + Permission Engine          │
│  user_id → role → allowed_collections[]      │
└──────────────────────┬───────────────────────┘
                       │ {allowed_collections[], clearance}
                       ▼
ZONE 3 — QUERY INTELLIGENCE (Gemini 2.0 Flash)
┌──────────────────────────────────────────────┐
│  Intent Classifier + Entity Extractor        │
│  + Query Router → target_collections[]       │
└──────────────────────┬───────────────────────┘
                       │ {intent, entities, target_collections[]}
                       ▼
ZONE 4 — RETRIEVAL ENGINE
┌──────────────────────────────────────────────┐
│  Semantic Search (ChromaDB cosine)           │
│  + BM25 Keyword Search                       │
│  + RRF Merger                                │
│  + Post-Retrieval RBAC Filter                │
└──────────────────────┬───────────────────────┘
                       │ filtered_chunks[]
                       ▼
ZONE 5 — VECTOR STORE (ChromaDB local)
┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐
│pdf_coll  │ │csv_coll  │ │json_coll │ │sql_coll  │
│+metadata │ │+metadata │ │+metadata │ │+metadata │
└──────────┘ └──────────┘ └──────────┘ └──────────┘
                       │
                       ▼
ZONE 6 — GENERATION (Gemini 1.5 Flash)
┌──────────────────────────────────────────────┐
│  Context Builder → Gemini → Response         │
│  Formatter (answer + sources + confidence)   │
└──────────────────────┬───────────────────────┘
                       │ structured JSON response
                       ▼
ZONE 7 — INGESTION PIPELINE (offline, run once)
┌──────────────────────────────────────────────┐
│  Parsers → Chunker → Tagger → Embedder       │
│  → ChromaDB Writer                           │
└──────────────────────────────────────────────┘

ZONE 8 — SYNTHETIC DATA
┌──────────────────────────────────────────────┐
│  data/raw/finance, hr, engineering,          │
│  compliance, logs, operations                │
│  + access_policies.json + users.json         │
└──────────────────────────────────────────────┘
```

---

## 3. End-to-End Data Flow

```
1. User sends natural language query with JWT token
2. API Gateway validates token, extracts user_id + role
3. RBAC Engine maps role → allowed_collections[]
4. Query Processor (Gemini Flash) classifies intent + routes to target_collections
5. Hybrid Search runs semantic + BM25 on target_collections
6. RRF Merger combines and re-ranks results
7. Post-Retrieval RBAC Filter strips unauthorized chunks
8. Context Builder formats chunks into labeled prompt
9. Gemini 1.5 Flash generates grounded answer with [SOURCE-N] citations
10. Response Formatter builds structured JSON with confidence score
11. Audit Logger writes trace entry to audit_log.jsonl
12. API returns structured response to client
```

---

## 4. Security Model — Dual RBAC

```
Layer 1: Pre-Query RBAC (Zone 2)
  Coarse-grained: blocks entire collections
  e.g. HR user cannot query engineering_logs collection at all
  Fast: no retrieval cost for blocked collections

Layer 2: Post-Retrieval RBAC (Zone 4)
  Fine-grained: filters individual chunks
  e.g. finance collection has exec-only salary docs
      finance user retrieves collection but chunk is filtered
  Defense-in-depth: catches documents with elevated clearance

Result: Even if Layer 1 is misconfigured, Layer 2 catches it.
        Logged in audit trail: rbac_filtered_count field.
```

---

## 5. Ingestion Pipeline

```
Raw Files (PDF/CSV/JSON/SQL)
    │
    ▼
Format Parsers (PyMuPDF, pandas, json, sqlite3)
    │  raw text per document
    ▼
Chunker (RecursiveCharacterTextSplitter)
    │  chunk_size=512, overlap=64
    ▼
Metadata Tagger (reads access_policies.json)
    │  attaches: source_file, doc_type, allowed_roles[], clearance_level
    ▼
Embedder (Gemini text-embedding-004, 768-dim)
    │  vector per chunk
    ▼
ChromaDB Writer
    │  stores: id, embedding, document, metadata
    ▼
4 Collections: pdf_collection, csv_collection, json_collection, sql_collection
```

---

## 6. Technology Map

| Layer | Technology | License / Cost |
|---|---|---|
| API Framework | FastAPI 0.111 | MIT / Free |
| Auth | PyJWT 2.8 | MIT / Free |
| LLM — Generation | Gemini 1.5 Flash | Google Free Tier |
| LLM — Routing | Gemini 2.0 Flash | Google Free Tier |
| Embeddings | Gemini text-embedding-004 | Google Free Tier |
| Vector Store | ChromaDB 0.5 | Apache 2.0 / Free |
| Keyword Search | rank_bm25 | Apache 2.0 / Free |
| PDF Parsing | pdfplumber | MIT / Free |
| Data Processing | pandas 2.x | BSD / Free |
| Data Generation | Faker 24.x | MIT / Free |
| Validation | Pydantic v2 | MIT / Free |
| Testing | pytest | MIT / Free |

---

## 7. Non-Functional Requirements

| Requirement | Target | How Achieved |
|---|---|---|
| Latency | < 5s per query | Gemini Flash (fast), top-5 chunks only |
| Security | Zero data leakage across roles | Dual RBAC — pre-query + post-retrieval |
| Grounding | No hallucination | System prompt constraint + temperature=0.1 |
| Explainability | Every answer citable | SOURCE labels in prompt, citations in response |
| Scalability | 100+ documents | ChromaDB persistent store, batched ingestion |
| Auditability | Full query trace | audit_log.jsonl with every query logged |
| Portability | Runs locally, no cloud infra | ChromaDB local, Gemini via API key only |

---

## 8. API Contract Summary

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | /api/v1/auth/login | None | Returns JWT for user |
| POST | /api/v1/query | JWT | Main RAG query endpoint |
| POST | /api/v1/ingest | JWT (admin) | Trigger ingestion pipeline |
| GET | /api/v1/health | None | Liveness check |
| GET | /api/v1/users | JWT (admin) | List users and roles |
| GET | /api/v1/sources | JWT | List indexed sources for role |

---

## 9. Response Schema

```json
{
  "answer": "Q3 net revenue was $4.2M, representing a 12% increase over Q2...",
  "sources": [
    {
      "file": "q3_financial_report.txt",
      "chunk_id": "fin_001_3",
      "doc_type": "txt",
      "snippet": "Net revenue for Q3 2024 was $4.2M...",
      "relevance_score": 0.91
    }
  ],
  "confidence": 0.89,
  "intent": "financial_query",
  "sources_searched": ["finance_txt", "finance_csv"],
  "rbac_filtered_count": 0,
  "retrieval_trace": [
    { "chunk_id": "fin_001_3", "score": 0.91, "source": "q3_financial_report.txt" }
  ],
  "response_time_ms": 1840
}
```

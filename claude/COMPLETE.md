# Enterprise RAG Intelligence Platform
## Complete Documentation — Architecture, Answer & Evaluation

---

## Hackathon Answer

**What We Built**

The idea was simple: employees at a company should be able to ask questions in plain English and get accurate answers — but only from data they're actually allowed to see. No hallucinations, no data leaks across roles.

We built a RAG system on top of FastAPI, ChromaDB, and Google's free Gemini API. It runs entirely on a laptop, no cloud setup, no paid services.

---

**1. How Retrieval Works**

The first thing we realized is that a single search strategy doesn't cut it for enterprise data. You have two very different types of queries coming in:

"What were our key challenges last quarter?" — this is conceptual, no exact keywords to match. "Find incident INC-2024-0047" — this is an exact lookup, semantic search will completely miss it.

So we run both in parallel. Semantic search (vector embeddings via ChromaDB) handles the conceptual queries. BM25 keyword search handles exact terms, dates, IDs, and product codes. Then we merge them using Reciprocal Rank Fusion — a simple formula that combines both rank lists without needing any training. A chunk that ranks well in both wins. A chunk that only appears in one still gets a score, just lower.

Before any of this happens, we also route the query. Gemini 2.0 Flash reads the question, figures out the intent (is this a finance question? an HR question?), and picks only the relevant collections to search. So a finance query never touches the HR or engineering data — which also naturally enforces access control at the search level before we even get to RBAC.

---

**2. How Access Control Works**

This was the part we spent the most time thinking through. The naive approach is to just filter results after retrieval — but that has a problem. If a user isn't supposed to see HR data at all, why are we even querying the HR collection? We'd be leaking the fact that certain data exists, wasting compute, and relying on a single filter that could fail.

So we built two layers.

Layer 1 — before retrieval. We look up the user's role in access_policies.json and get a list of collections they're allowed to touch. A finance user gets finance_txt and finance_csv. The HR collection is never queried — it's as if it doesn't exist for that user.

Layer 2 — after retrieval. Even within an allowed collection, some documents have higher clearance. The finance collection has exec-only salary records (clearance level 3). A regular finance analyst (clearance level 2) retrieves the collection fine, but those chunks get stripped before they ever reach the language model.

The key insight is that Layer 2 is a safety net for Layer 1. If there's ever a misconfiguration or a bug in the routing logic, the document-level filter still holds. Two independent checks.

Every query also logs how many chunks were filtered out. Auditors can see when a query tried to surface restricted content — without seeing what that content actually was.

---

**3. How We Prevent Hallucinations**

The model is told very explicitly what it's allowed to do: answer only using the retrieved context, never use training knowledge, and if the context doesn't have enough information, say so.

We set temperature to 0.1, which keeps the generation close to the retrieved text rather than letting it get creative. Every context chunk is labelled with its source file before being passed to the model, so it can cite inline as [SOURCE-1], [SOURCE-2], and so on.

The response also includes the raw snippet from each cited chunk, so users can read the original text themselves and verify the answer. We're not asking them to trust the AI — we're showing them exactly where it came from.

---

**4. What Gets Explained in Every Response**

One thing we cared about was making the system auditable, not just functional. So every response comes back with the system's interpretation of the question (useful if routing went wrong), which collections were actually searched, every chunk that was considered with its score and source file, how many chunks were withheld for access reasons, and the specific chunks used to write the answer with relevance scores and snippets.

If an answer looks wrong, you can trace exactly which chunks fed it, why they ranked where they did, and whether any data was filtered out. That's the level of transparency we were going for.

---

**The Stack**

Everything runs locally with one free API key. FastAPI for the API with auto-generated docs at /docs so anyone can test endpoints immediately. ChromaDB on disk for storing all embeddings — survives restarts, no Docker needed. Gemini 2.0 Flash for query understanding and routing. Gemini 1.5 Flash for generating the final answer. Gemini text-embedding-004 for turning chunks into vectors at ingestion time. BM25 via rank_bm25 for keyword search — pure Python, no API calls, fast.

Synthetic data covers 6 departments (finance, HR, engineering, compliance, operations, legal) across 4 file formats with 6 user roles and 5 clearance levels — enough to exercise every access control boundary in the system.

---
---

## Architecture Diagrams

### Diagram 1 — System Architecture (8 Zones)

```mermaid
flowchart TD
    subgraph Z0["ZONE 0 · Client Layer"]
        direction LR
        WebUI["Web UI / Chat"]
        CLI["CLI Terminal"]
        AdminUI["Admin Dashboard"]
    end

    subgraph Z1["ZONE 1 · API Gateway (FastAPI)"]
        direction LR
        RL["Rate Limiter"] --> VAL["Validator"] --> JWT["JWT Middleware"]
    end

    subgraph Z2["ZONE 2 · RBAC Layer"]
        direction LR
        IS["Identity Store\nusers.json"] --> PE["Permission Engine\naccess_policies.json"]
    end

    subgraph Z3["ZONE 3 · Query Intelligence (Gemini 2.0 Flash)"]
        direction LR
        IC["Intent Classifier"] --> EE["Entity Extractor"] --> QR["Query Router"]
    end

    subgraph Z4["ZONE 4 · Retrieval Engine"]
        direction LR
        SS["Semantic Search\n(ChromaDB cosine)"]
        KS["BM25 Keyword Search\n(rank_bm25)"]
        RRF["RRF Merger\n(re-ranker)"]
        PF["Post-Retrieval\nRBAC Filter"]
        SS & KS --> RRF --> PF
    end

    subgraph Z5["ZONE 5 · Vector Store (ChromaDB local)"]
        direction LR
        PC["finance_txt\n+ metadata"]
        CC["finance_csv\n+ metadata"]
        JC["logs_json\n+ metadata"]
        SC["hr_txt · eng_txt\ncompliance_txt · ops_csv"]
    end

    subgraph Z6["ZONE 6 · Generation (Gemini 1.5 Flash)"]
        direction LR
        CB["Context Builder"] --> GG["Gemini Generator"] --> RF["Response Formatter\nanswer · sources · confidence"]
    end

    subgraph Z7["ZONE 7 · Ingestion Pipeline (offline)"]
        direction LR
        FP["Format Parsers\nPyMuPDF · pandas · json · sqlite3"]
        CK["Chunker\n512 tok / 64 overlap"]
        TG["Metadata Tagger\naccess_policies.json"]
        EM["Embedder\nGemini text-embedding-004 · 768-dim"]
        CW["ChromaDB Writer"]
        FP --> CK --> TG --> EM --> CW
    end

    subgraph Z8["ZONE 8 · Synthetic Data"]
        direction LR
        RD["Raw Files\nfinance · hr · engineering\ncompliance · logs · operations"]
        AP["access_policies.json\nusers.json"]
    end

    WebUI & CLI & AdminUI -->|"HTTPS + JWT Bearer"| RL
    JWT -->|"user_id + role"| PE
    PE -->|"allowed_collections[]"| IC
    QR -->|"target_collections[]"| SS
    QR -->|"target_collections[]"| KS
    SS <-->|cosine similarity| PC & CC & JC & SC
    KS <-->|term frequency| PC & CC & JC & SC
    PF -->|"filtered_chunks[]"| CB
    RF -->|"structured JSON + audit log"| JWT
    RD --> FP
    AP --> TG
    CW --> PC & CC & JC & SC
```

---

### Diagram 2 — End-to-End Query Flow (Sequence)

```mermaid
sequenceDiagram
    actor U as User
    participant GW as API Gateway
    participant RBAC as RBAC Engine
    participant QI as Query Intelligence (Gemini 2.0 Flash)
    participant RE as Retrieval Engine
    participant VS as ChromaDB
    participant GEN as Generator (Gemini 1.5 Flash)
    participant AL as Audit Logger

    U->>GW: POST /query {query, JWT}
    GW->>GW: Validate JWT → extract user_id + role
    GW->>RBAC: resolve_permissions(user_id)
    RBAC->>RBAC: users.json + access_policies.json
    RBAC-->>GW: RBACContext {allowed_collections[], clearance}

    GW->>QI: process_query(query, rbac_ctx)
    QI->>QI: classify intent + extract entities
    QI->>QI: route → target_collections ⊆ allowed_collections
    QI-->>GW: QueryContext {intent, entities, target_collections[]}

    GW->>RE: retrieve(query_ctx, rbac_ctx, top_k=5)
    RE->>VS: semantic_search(embedding, target_collections)
    VS-->>RE: top-K chunks (cosine score)
    RE->>VS: bm25_search(query_text, target_collections)
    VS-->>RE: top-K chunks (BM25 score)
    RE->>RE: rrf_merge(semantic, keyword)
    RE->>RE: filter_chunks — post-retrieval RBAC
    RE-->>GW: filtered_chunks[] + rbac_filtered_count

    GW->>GEN: generate_answer(context_str, query)
    GEN->>GEN: build_context — labeled [SOURCE-N] blocks
    GEN->>GEN: Gemini call (temp=0.1, grounded)
    GEN->>GEN: format_response — answer + citations + confidence
    GEN-->>GW: QueryResponse JSON

    GW->>AL: log_query(trace → audit_log.jsonl)
    GW-->>U: QueryResponse {answer, sources, confidence, intent, retrieval_trace, rbac_filtered_count}
```

---

### Diagram 3 — Dual-Layer RBAC (Security Model)

```mermaid
flowchart LR
    Q["User Query\n(role=finance, clearance=2)"]

    subgraph L1["LAYER 1 · Pre-Query RBAC (Zone 2)"]
        direction TB
        CM["Collection Map\nfinance → [finance_txt, finance_csv]"]
        BLOCK1["BLOCKED:\nhr_txt, engineering_txt\ncompliance_txt, logs_json"]
        ALLOW1["ALLOWED:\nfinance_txt, finance_csv"]
    end

    subgraph L2["LAYER 2 · Post-Retrieval RBAC (Zone 4)"]
        direction TB
        chunks["Retrieved Chunks\n(from finance_txt, finance_csv)"]
        BLOCK2["STRIPPED:\nexpense_records chunk\n(clearance=3, exec-only)"]
        ALLOW2["PASSED:\nq3_financial_report chunks\nbudget_2024 chunks\n(clearance 2)"]
    end

    GEN["Gemini Generator\nsees only permitted chunks"]
    AUDIT["Audit Log\nrbac_filtered_count: 1"]

    Q --> CM
    CM --> BLOCK1
    CM --> ALLOW1
    ALLOW1 --> chunks
    chunks --> BLOCK2
    chunks --> ALLOW2
    ALLOW2 --> GEN
    BLOCK1 & BLOCK2 --> AUDIT
```

---

### Diagram 4 — Ingestion Pipeline

```mermaid
flowchart TD
    subgraph SRC["Raw Data Sources (ZONE 8)"]
        PDF["PDFs / TXT\nq3_financial_report.txt\nemployee_handbook.txt\nsystem_architecture.txt"]
        CSV["CSV Files\nbudget_2024.csv\nemployee_records.csv\noperational_metrics.csv"]
        JSON["JSON Logs\nsystem_logs.json\nsecurity_alerts.json"]
        POL["access_policies.json\nusers.json"]
    end

    subgraph PIPE["Ingestion Pipeline (ZONE 7)"]
        direction TB
        FP["Format Parsers\nPyMuPDF · pandas · json · sqlite3"]
        CK["RecursiveCharacterTextSplitter\nchunk_size=512, overlap=64"]
        TG["Metadata Tagger\nsource_file · doc_type · allowed_roles · clearance_level · dept"]
        EM["Gemini text-embedding-004\nbatch_size=20 · 768-dim"]
        CW["ChromaDB Writer\nupsert: id · embedding · document · metadata"]
        FP --> CK --> TG --> EM --> CW
    end

    subgraph STORE["Vector Store (ZONE 5)"]
        direction LR
        FTC["finance_txt"]
        FCC["finance_csv"]
        HTC["hr_txt"]
        ETC["engineering_txt"]
        CTC["compliance_txt"]
        LJC["logs_json"]
        OCC["operations_csv"]
    end

    PDF & CSV & JSON --> FP
    POL --> TG
    CW --> FTC & FCC & HTC & ETC & CTC & LJC & OCC
```

---
---

## Evaluation Against Challenge Requirements

### Scoring Summary

| Scored Category | Max | Score | Reasoning |
|---|---|---|---|
| Intelligent Retrieval | 25 | 23/25 | Hybrid search + RRF + query routing is best-practice. Minor gap: no cross-encoder re-ranker. |
| Secure Access Control | 25 | 24/25 | Dual-layer RBAC is defense-in-depth. JWT is correct. Minor gap: no token revocation. |
| Accurate Answer Generation | 25 | 22/25 | Grounded prompt + temperature=0.1 + citations are solid. Confidence formula is heuristic only. |
| Explainability | 25 | 23/25 | retrieval_trace, rbac_filtered_count, citations all present. Missing: per-chunk selection reasoning. |
| **Total** | **100** | **92/100** | |

---

### Category 1: Intelligent Retrieval — 23/25

**Strengths**

Hybrid search (semantic + BM25 + RRF) is the correct choice for enterprise data. Exact-match queries like incident IDs, employee numbers, and dates rely on BM25; conceptual queries rely on semantic. RRF fuses both with no learnable parameters — it works across mismatched score scales (cosine vs BM25) without any training data.

Query-aware routing via Gemini 2.0 Flash classifies intent and selects only the relevant collections, preventing noisy results from irrelevant sources while respecting RBAC bounds simultaneously. Query enrichment rewrites the user's raw query before embedding, which meaningfully improves retrieval alignment. Cross-source retrieval across 4 collection types (PDF/TXT, CSV, JSON, SQL) with a unified chunk schema handles true enterprise data heterogeneity.

**Gaps**

No cross-encoder re-ranker after RRF. RRF score is a ranking heuristic, not a semantic relevance score. A 2-stage pipeline (retrieve top-20, re-rank to top-5) would push precision higher. No query expansion (e.g. HyDE — Hypothetical Document Embeddings) for sparse or ambiguous queries.

---

### Category 2: Secure Access Control — 24/25

**Strengths**

Dual-layer RBAC is the architecturally correct approach. Layer 1 (collection gate) is cheap and fast — blocked collections are never touched, zero vector DB cost, no existence leakage. Layer 2 (chunk-level clearance filter) provides defense-in-depth and handles intra-collection document restrictions. If a bug misconfigures Layer 1, Layer 2 still holds independently.

Clearance levels (1–5) layered on top of role-based access give fine-grained control — a finance user at clearance 2 cannot see exec-only salary docs at clearance 3, even within their permitted collection. The rbac_filtered_count field in both the audit log and the response allows auditors to detect when a query attempted to surface restricted content without revealing what that content was.

**Gaps**

JWT revocation is acknowledged in the tradeoffs document but not implemented. A stolen token is valid until expiry (1 hour). For a real enterprise, a Redis blacklist or short-lived refresh token pair is required. Password hashing algorithm is not explicitly specified in the design documents.

---

### Category 3: Accurate Answer Generation — 22/25

**Strengths**

The grounded prompt design with explicit strict rules that forbid using training knowledge is the right pattern. The fallback ("I don't have sufficient information in the accessible documents to answer this question") handles the no-context case gracefully rather than hallucinating. Temperature at 0.1 minimises creative generation. Inline [SOURCE-N] citations are wired into both the prompt template and the response schema, closing the loop between the answer text and the specific chunks it drew from. The snippet field in each source citation lets users verify the answer against the raw source text.

**Gaps**

The confidence score is heuristic, not calibrated to factuality. A model that retrieves high-scoring chunks but generates an incorrect synthesis would still show high confidence. There is no faithfulness check — an LLM-as-judge call that scores whether the answer is actually entailed by the retrieved context would be the single most effective anti-hallucination addition. No streaming support — a 5-second ceiling may feel slow in a live demo.

---

### Category 4: Explainability — 23/25

**Strengths**

The retrieval_trace array in every response exposes each chunk's score, source file, and collection — full retrieval transparency without needing a debug log. The rbac_filtered_count is transparent about the information being hidden without revealing what that information is. The intent field shows the system's interpretation of the query, which helps users catch misrouting. The audit log stores the full trace independently of the user-facing response, providing an immutable record decoupled from the API.

**Gaps**

No per-chunk attribution in the final answer — the model does not indicate which [SOURCE-N] citations drove which sentences. The confidence score formula is documented in the LLD but not exposed in decomposed form in the response. Showing the component scores (rrf_avg, diversity_bonus, coverage) alongside the final number would make it interpretable rather than opaque.

---

### Cross-Cutting Strengths

| Strength | Detail |
|---|---|
| Zero-cost stack | Gemini Free + ChromaDB local + FastAPI — entire system runs on a laptop with one API key |
| Offline ingestion / online query separation | Ingestion pipeline is decoupled — the query path never blocks on ingestion latency |
| Pydantic v2 schema enforcement | Every I/O boundary is type-validated — no silent data corruption between zones |
| Single-provider LLM + embeddings | Gemini for both embedding and generation ensures semantic consistency |
| Auto Swagger UI | FastAPI /docs gives evaluators a live testable interface with no curl commands needed |
| Synthetic data coverage | 6 departments × 4 file formats × 5 clearance levels × 6 roles — comprehensive RBAC test matrix |

---

### Risk Register

| Risk | Severity | Mitigation Present | Recommendation |
|---|---|---|---|
| ChromaDB not production-grade beyond 100K chunks | Medium | Noted in NFR table | Add Weaviate/Qdrant migration path |
| Gemini Free tier: 15 RPM, 1500 RPD embeddings | Medium | Batching with sleep in embedder.py | Add local sentence-transformers fallback for ingestion |
| JWT cannot be revoked | High | Noted in tradeoffs | Add Redis token blacklist for logout |
| Confidence score not calibrated to factuality | Medium | No | Add LLM-as-judge faithfulness layer |
| BM25 index rebuilt in RAM on every query | Low | Implicit | Pre-build and pickle BM25 index at ingestion time |

---

### Overall Verdict

The design is well-suited for the challenge. The architectural choices are justified, the security model is genuinely defense-in-depth with two independent enforcement layers, and the explainability surface directly addresses all four scored dimensions. The primary gaps are a missing faithfulness verification layer and an uncalibrated confidence score — both fixable additions that would push this from a strong submission to a best-in-class one.

**Estimated score: 92 / 100**

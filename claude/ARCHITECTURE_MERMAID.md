# Architecture Diagrams & Evaluation
# Enterprise RAG Intelligence Platform

---

## Diagram 1 — System Architecture (8 Zones)

```mermaid
flowchart TD
    subgraph Z0["ZONE 0 · Client Layer"]
        direction LR
        WebUI["🖥 Web UI / Chat"]
        CLI["💻 CLI Terminal"]
        AdminUI["⚙️ Admin Dashboard"]
    end

    subgraph Z1["ZONE 1 · API Gateway  (FastAPI)"]
        direction LR
        RL["Rate Limiter"] --> VAL["Validator"] --> JWT["JWT Middleware"]
    end

    subgraph Z2["ZONE 2 · RBAC Layer"]
        direction LR
        IS["Identity Store\nusers.json"] --> PE["Permission Engine\naccess_policies.json"]
    end

    subgraph Z3["ZONE 3 · Query Intelligence  (Gemini 2.0 Flash)"]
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

    subgraph Z5["ZONE 5 · Vector Store  (ChromaDB local)"]
        direction LR
        PC["pdf_collection\n+ metadata"]
        CC["csv_collection\n+ metadata"]
        JC["json_collection\n+ metadata"]
        SC["sql_collection\n+ metadata"]
    end

    subgraph Z6["ZONE 6 · Generation  (Gemini 1.5 Flash)"]
        direction LR
        CB["Context Builder"] --> GG["Gemini Generator"] --> RF["Response Formatter\nanswer · sources · confidence"]
    end

    subgraph Z7["ZONE 7 · Ingestion Pipeline  (offline / admin)"]
        direction LR
        FP["Format Parsers\nPyMuPDF · pandas · json · sqlite3"]
        CK["Chunker\n512 tok / 64 overlap"]
        TG["Metadata Tagger\naccess_policies.json"]
        EM["Embedder\nGemini text-embedding-004\n768-dim"]
        CW["ChromaDB Writer"]
        FP --> CK --> TG --> EM --> CW
    end

    subgraph Z8["ZONE 8 · Synthetic Data"]
        direction LR
        RD["Raw Files\nfinance · hr · engineering\ncompliance · logs · operations"]
        AP["access_policies.json\nusers.json"]
    end

    %% Client → Gateway
    WebUI & CLI & AdminUI -->|"HTTPS + JWT Bearer"| RL

    %% Gateway → RBAC
    JWT -->|"user_id + role"| PE

    %% RBAC → Query Intelligence
    PE -->|"allowed_collections[]"| IC

    %% Query Intelligence → Retrieval
    QR -->|"target_collections[]"| SS
    QR -->|"target_collections[]"| KS

    %% Retrieval ↔ Vector Store
    SS <-->|cosine similarity| PC & CC & JC & SC
    KS <-->|term frequency| PC & CC & JC & SC

    %% Retrieval → Generation
    PF -->|"filtered_chunks[]"| CB

    %% Generation → Gateway (response)
    RF -->|"structured JSON\n+ audit log"| JWT

    %% Ingestion feeds Vector Store
    RD --> FP
    AP --> TG
    CW --> PC & CC & JC & SC
```

---

## Diagram 2 — End-to-End Query Flow (Sequence)

```mermaid
sequenceDiagram
    actor U as User
    participant GW as API Gateway
    participant RBAC as RBAC Engine
    participant QI as Query Intelligence<br/>(Gemini 2.0 Flash)
    participant RE as Retrieval Engine
    participant VS as ChromaDB
    participant GEN as Generator<br/>(Gemini 1.5 Flash)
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
    RE->>RE: filter_chunks (post-retrieval RBAC)
    RE-->>GW: filtered_chunks[] + rbac_filtered_count

    GW->>GEN: generate_answer(context_str, query)
    GEN->>GEN: build_context (labeled [SOURCE-N] blocks)
    GEN->>GEN: Gemini call (temp=0.1, grounded)
    GEN->>GEN: format_response (answer + citations + confidence)
    GEN-->>GW: QueryResponse JSON

    GW->>AL: log_query(trace entry → audit_log.jsonl)
    GW-->>U: QueryResponse {answer, sources, confidence,<br/>intent, retrieval_trace, rbac_filtered_count}
```

---

## Diagram 3 — Dual-Layer RBAC (Security Model)

```mermaid
flowchart LR
    Q["User Query\n(role=finance, clearance=2)"]

    subgraph L1["LAYER 1 · Pre-Query RBAC  (Zone 2)"]
        direction TB
        CM["Collection Map\nfinance → [finance_txt, finance_csv]"]
        BLOCK1["✗ Block:\nhr_txt, engineering_txt\ncompliance_txt, logs_json"]
        ALLOW1["✓ Allow:\nfinance_txt, finance_csv"]
    end

    subgraph L2["LAYER 2 · Post-Retrieval RBAC  (Zone 4)"]
        direction TB
        chunks["Retrieved Chunks\n(from finance_txt, finance_csv)"]
        BLOCK2["✗ Strip:\nexpense_records.csv chunk\n(clearance=3, exec-only)"]
        ALLOW2["✓ Pass:\nq3_financial_report chunks\nbudget_2024 chunks\n(clearance ≤ 2)"]
    end

    GEN["Gemini Generator\nonly sees ✓ chunks"]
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

## Diagram 4 — Ingestion Pipeline

```mermaid
flowchart TD
    subgraph SRC["Raw Data Sources  (ZONE 8)"]
        PDF["PDFs / TXT\nq3_financial_report.txt\nemployee_handbook.txt\nsystem_architecture.txt..."]
        CSV["CSV Files\nbudget_2024.csv\nemployee_records.csv\noperational_metrics.csv..."]
        JSON["JSON Logs\nsystem_logs.json\nsecurity_alerts.json"]
        POL["access_policies.json\nusers.json"]
    end

    subgraph PIPE["Ingestion Pipeline  (ZONE 7)"]
        direction TB
        FP["Format Parsers\nPyMuPDF · pandas · json · sqlite3\n→ raw text strings"]
        CK["RecursiveCharacterTextSplitter\nchunk_size=512, overlap=64\n→ list of text chunks"]
        TG["Metadata Tagger\nattach: source_file · doc_type\nallowed_roles[] · clearance_level · dept"]
        EM["Gemini text-embedding-004\nbatch_size=20 · 768-dim\n→ list of float vectors"]
        CW["ChromaDB Writer\nupsert: id · embedding · document · metadata"]
    end

    subgraph STORE["Vector Store  (ZONE 5)"]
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
    FP --> CK --> TG --> EM --> CW
    CW --> FTC & FCC & HTC & ETC & CTC & LJC & OCC
```

---

## Evaluation — Fit Against Challenge Requirements

### Scoring Summary

| Scored Category | Max | Score | Reasoning |
|---|---|---|---|
| **Intelligent Retrieval** | 25 | **23/25** | Hybrid search + RRF + query routing is best-practice. Minor gap: no cross-encoder re-ranker. |
| **Secure Access Control** | 25 | **24/25** | Dual-layer RBAC is defense-in-depth. JWT is correct. Minor gap: no token revocation mechanism. |
| **Accurate Answer Generation** | 25 | **22/25** | Grounded prompt + temperature=0.1 + citations are solid. Confidence formula is heuristic, not calibrated. |
| **Explainability** | 25 | **23/25** | retrieval_trace, rbac_filtered_count, source citations all present. Missing: per-chunk reasoning about why it was chosen. |
| **Total** | 100 | **92/100** | |

---

### Category 1: Intelligent Retrieval — 23/25

**Strengths:**
- **Hybrid search (semantic + BM25 + RRF)** is the correct choice for enterprise data. Exact-match queries (incident IDs, employee numbers, dates) rely on BM25; conceptual queries rely on semantic. RRF fuses both with no learnable parameters.
- **Query-aware routing** via Gemini 2.0 Flash classifies intent and selects only the relevant collections — prevents noisy results from irrelevant sources and respects RBAC bounds simultaneously.
- **Query enrichment** (enriched_query field in QueryContext) rewrites the user's raw query for better embedding alignment — a meaningful retrieval quality improvement.
- **Cross-source retrieval** across 4 collection types (PDF/TXT, CSV, JSON, SQL) with unified chunk schema handles true enterprise data heterogeneity.

**Gaps:**
- No **cross-encoder re-ranker** (e.g. `sentence-transformers/ms-marco-MiniLM`) after RRF. RRF score is a ranking heuristic, not a semantic relevance score. A 2-stage pipeline (retrieve top-20 → re-rank to top-5) would push precision higher.
- No **query expansion** (e.g. HyDE — Hypothetical Document Embeddings) for sparse or ambiguous queries.
- ChromaDB's `WHERE` metadata filter is applied at the collection level; **intra-collection semantic filtering** (e.g. restrict to `dept=finance` chunks only) is not explicitly wired in the retrieval code shown.

---

### Category 2: Secure Access Control — 24/25

**Strengths:**
- **Dual-layer RBAC** is the architecturally correct approach. Layer 1 (collection gate) is cheap and fast; Layer 2 (chunk-level clearance filter) provides defense-in-depth and handles intra-collection document restrictions.
- **Clearance levels (1–5)** layered on top of role-based access gives fine-grained control — a finance user (clearance=2) cannot see exec-only salary docs (clearance=3) even within their permitted collection.
- **rbac_filtered_count** in the audit log and response is a crucial compliance feature — allows auditors to detect when a user query attempted to surface restricted content.
- `security_alerts.json` locked to `admin` only with `clearance=5` shows the model handles the highest-sensitivity documents correctly.
- **Audit trail** (`audit_log.jsonl`) captures every query with user, role, intent, chunks used — full accountability.

**Gaps:**
- **JWT revocation** is acknowledged in TRADEOFFS.md but not implemented. A stolen token is valid until expiry (1 hour). For a real enterprise, a Redis blacklist or short-lived refresh token pair is required.
- **Password storage**: `password_hash` field in users.json suggests bcrypt/argon2 hashing is intended but the actual hashing algorithm isn't specified in the design. If plain bcrypt is used with default rounds, it's acceptable; if MD5/SHA1, it's a vulnerability.
- No **RBAC for the ingestion endpoint** beyond "admin-only" — no audit of what data was ingested and by whom at the document level.

---

### Category 3: Accurate Answer Generation — 22/25

**Strengths:**
- **Grounded prompt design** with `STRICT RULES` that explicitly forbid using training knowledge is the right pattern. Rule 3 ("I don't have sufficient information...") provides a graceful fallback instead of hallucination.
- `temperature=0.1` minimizes creative generation and keeps the model close to the retrieved context.
- **[SOURCE-N] inline citations** wired into both the prompt template and the response schema close the loop between the answer text and the specific chunks it drew from.
- `snippet` field in SourceCitation exposes the raw chunk text — users can verify the answer against the source directly.

**Gaps:**
- **Confidence score is heuristic**, not calibrated. `weighted_avg_score × source_diversity_bonus × context_coverage` is a reasonable proxy but doesn't correlate directly with answer factuality. A model that retrieves high-scoring chunks but generates an incorrect synthesis would still show high confidence.
- No **faithfulness check** (e.g. an LLM-as-judge call that scores whether the answer is entailed by the retrieved context). This is the single most effective anti-hallucination layer missing from the design.
- The `source_diversity_bonus` in the confidence formula slightly *rewards* multi-source answers — but multi-source answers are actually harder to ground correctly and may require more caution, not less.
- No **streaming** support — a 5-second latency ceiling for complex queries may feel slow in a live demo without progressive token output.

---

### Category 4: Explainability — 23/25

**Strengths:**
- **`retrieval_trace[]`** in the response exposes every chunk's score, source, and collection — full retrieval transparency without needing to open a debug log.
- **`rbac_filtered_count`** tells the user (and auditors) exactly how many chunks were withheld due to RBAC — the system is transparent about the information it's hiding without revealing what that information was.
- **`sources_searched`** list shows which collections were queried, allowing users to understand the scope of the search.
- **`intent` field** in the response shows the system's interpretation of the query — helps users correct misrouting ("this was classified as engineering_query but I meant finance").
- **Audit log** stores the full trace independently of the user-facing response, providing an immutable explainability record.

**Gaps:**
- No **per-chunk attribution score** in the final answer — the model doesn't indicate which [SOURCE-N] citations contributed most to which sentences in the answer.
- No **"why this chunk was selected"** explanation (e.g. which query terms or concepts matched). A query like "Q3 revenue" matching a chunk because of BM25 on "Q3" vs semantic match on "revenue growth" is invisible to the user.
- The **confidence score formula** is documented in the LLD but not exposed in the response in a decomposed form. Showing `{"rrf_avg": 0.786, "diversity_bonus": 1.02, "coverage": 1.0}` alongside the final `0.80` would make the score interpretable rather than opaque.

---

### Architectural Strengths (Cross-Cutting)

| Strength | Detail |
|---|---|
| **Zero-cost stack** | Gemini Free + ChromaDB local + FastAPI — entire system runs on a laptop with one API key |
| **Offline ingestion / online query separation** | Ingestion pipeline (Zone 7) is decoupled — the query path never blocks on ingestion latency |
| **Pydantic v2 schema enforcement** | Every I/O boundary is type-validated — no silent data corruption between zones |
| **Single-provider LLM + embeddings** | Gemini for both embedding and generation ensures semantic consistency between retrieval and generation spaces |
| **Auto Swagger UI** | FastAPI `/docs` endpoint gives evaluators a live testable interface without writing curl commands |
| **Synthetic data coverage** | 6 departments × 4 file formats × multi-clearance levels provides comprehensive RBAC test matrix |

---

### Risk Register

| Risk | Severity | Mitigation Present? | Recommendation |
|---|---|---|---|
| ChromaDB not production-grade for >100K chunks | Medium | Acknowledged in NFR table | Add Weaviate/Qdrant migration path note |
| Gemini Free tier: 15 RPM, 1500 RPD embeddings | Medium | Batching + sleep in embedder.py | Add local sentence-transformers fallback for ingestion |
| JWT cannot be revoked (stolen token) | High | Noted in TRADEOFFS.md | Add Redis token blacklist for logout |
| Confidence score not calibrated to factuality | Medium | No | Add LLM-as-judge faithfulness layer |
| BM25 index held in RAM per query (not persisted) | Low | Implicit in architecture | Pre-build BM25 index at ingestion time and pickle it |
| No rate limiting per user (only global) | Low | No | Add per-user rate limit in JWT middleware |

---

### Overall Verdict

The design is **well-suited for the challenge**. The architectural choices are justified, the security model is genuinely defense-in-depth, and the explainability surface (trace, citations, filtered count) directly addresses all four scored dimensions. The primary gaps are a missing faithfulness verification layer and uncalibrated confidence scoring — both fixable additions that would push this from a strong submission to a best-in-class one.

**Estimated score: 92/100**

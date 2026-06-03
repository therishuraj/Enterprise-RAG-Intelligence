# Low Level Design (LLD)
# Enterprise RAG Intelligence Platform

---

## 1. Module Breakdown

```
src/
├── api/
│   ├── main.py            FastAPI app, route handlers
│   ├── middleware.py       JWT decode, rate limiter
│   └── schemas.py          Pydantic models for I/O
├── rbac/
│   ├── engine.py           resolve_permissions(user_id) → RBACContext
│   └── filter.py           filter_chunks(chunks, rbac_ctx) → list[Chunk]
├── query/
│   └── processor.py        process_query(query, rbac_ctx) → QueryContext
├── retrieval/
│   ├── semantic.py         semantic_search(query_vec, collections, k) → list[Chunk]
│   ├── keyword.py          bm25_search(query_text, collections, k) → list[Chunk]
│   ├── merger.py           rrf_merge(semantic, keyword) → list[Chunk]
│   └── orchestrator.py     retrieve(query_ctx, rbac_ctx) → list[Chunk]
├── generation/
│   ├── context_builder.py  build_context(chunks) → str
│   ├── generator.py        generate(context, query) → str
│   └── formatter.py        format_response(raw, chunks, meta) → QueryResponse
├── ingestion/
│   ├── parsers.py          parse_pdf/csv/json/sql(path) → list[str]
│   ├── chunker.py          chunk_text(text, size, overlap) → list[str]
│   ├── tagger.py           tag_chunks(chunks, policy) → list[ChunkDoc]
│   └── embedder.py         embed_batch(texts) → list[list[float]]
├── vector_store/
│   ├── store.py            get_collection(name) → Collection
│   └── writer.py           upsert_chunks(collection, chunks) → None
└── utils/
    ├── auth.py             create_token / decode_token
    ├── logger.py           log_query(entry) → None
    └── config.py           Settings (env vars, constants)
```

---

## 2. Data Models

### UserContext (resolved from JWT)
```python
@dataclass
class UserContext:
    user_id: str          # "U001"
    name: str             # "Alice"
    role: str             # "finance"
    clearance: int        # 1-5
    dept: str             # "accounting"
```

### RBACContext (output of engine.py)
```python
@dataclass
class RBACContext:
    user: UserContext
    allowed_collections: list[str]   # ["finance_txt", "finance_csv"]
    clearance_level: int             # 2
```

### QueryContext (output of processor.py)
```python
@dataclass
class QueryContext:
    raw_query: str
    enriched_query: str              # query rewritten for better retrieval
    intent: str                      # "financial_query"
    entities: dict                   # {"date_range": "Q3 2024", "dept": "finance"}
    target_collections: list[str]    # subset of allowed_collections
```

### Chunk (retrieved document chunk)
```python
@dataclass
class Chunk:
    chunk_id: str
    text: str
    score: float                     # combined RRF score
    source_file: str
    doc_type: str                    # "txt", "csv", "json", "sql"
    page_or_row: str                 # "page 3" or "rows 45-52"
    allowed_roles: list[str]
    clearance_level: int
    collection: str
```

### ChunkDoc (for ingestion, stored in ChromaDB)
```python
@dataclass
class ChunkDoc:
    id: str
    text: str
    embedding: list[float]
    metadata: dict    # source_file, doc_type, allowed_roles, clearance_level, dept_tag
```

---

## 3. Pydantic API Schemas (schemas.py)

```python
class LoginRequest(BaseModel):
    user_id: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    expires_in: int

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)

class SourceCitation(BaseModel):
    file: str
    chunk_id: str
    doc_type: str
    snippet: str
    relevance_score: float
    page_or_row: str

class RetrievalTrace(BaseModel):
    chunk_id: str
    score: float
    source: str
    collection: str

class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceCitation]
    confidence: float               # 0.0 - 1.0
    intent: str
    sources_searched: list[str]
    rbac_filtered_count: int
    retrieval_trace: list[RetrievalTrace]
    response_time_ms: int
```

---

## 4. ChromaDB Collection Schema

Each of the 4 collections stores chunks with this shape:

```
Collection Name: "finance_txt" | "finance_csv" | "hr_txt" | "engineering_txt"
                 "compliance_txt" | "logs_json" | "operations_csv"

Document Fields:
  ids:        ["dept_filename_chunkN"]          e.g. "finance_q3report_003"
  documents:  ["raw text of this chunk"]
  embeddings: [[0.12, -0.34, ...]]              768-dim Gemini embedding
  metadatas:  [{
    "source_file":     "q3_financial_report.txt",
    "doc_type":        "txt",
    "dept":            "finance",
    "allowed_roles":   "finance,admin",          # stored as comma-sep string
    "clearance_level": 2,
    "page_or_row":     "section 2",
    "chunk_index":     3
  }]
```

Note: ChromaDB metadata values must be str/int/float — lists stored as comma-separated strings,
split back on retrieval.

---

## 5. RBAC Data Models

### users.json
```json
{
  "U001": { "name": "Alice Chen",    "role": "finance",     "dept": "accounting",  "clearance": 2, "password_hash": "..." },
  "U002": { "name": "Bob Kumar",     "role": "hr",          "dept": "people_ops",  "clearance": 2, "password_hash": "..." },
  "U003": { "name": "Carol Smith",   "role": "engineering", "dept": "platform",    "clearance": 3, "password_hash": "..." },
  "U004": { "name": "David Park",    "role": "admin",       "dept": "it",          "clearance": 5, "password_hash": "..." },
  "U005": { "name": "Eva Martinez",  "role": "analyst",     "dept": "strategy",    "clearance": 2, "password_hash": "..." },
  "U006": { "name": "Frank Wilson",  "role": "legal",       "dept": "compliance",  "clearance": 3, "password_hash": "..." }
}
```

### access_policies.json
```json
{
  "role_collection_map": {
    "admin":       ["finance_txt","finance_csv","hr_txt","engineering_txt","compliance_txt","logs_json","operations_csv"],
    "finance":     ["finance_txt","finance_csv"],
    "hr":          ["hr_txt","finance_csv"],
    "engineering": ["engineering_txt","logs_json","operations_csv"],
    "analyst":     ["finance_csv","operations_csv","engineering_txt"],
    "legal":       ["compliance_txt","hr_txt"]
  },
  "document_clearance": {
    "q3_financial_report.txt":   { "allowed_roles": ["finance","admin"],       "clearance": 2 },
    "budget_2024.csv":           { "allowed_roles": ["finance","admin"],       "clearance": 2 },
    "expense_records.csv":       { "allowed_roles": ["finance","admin"],       "clearance": 3 },
    "employee_handbook.txt":     { "allowed_roles": ["hr","admin","all"],      "clearance": 1 },
    "leave_policy.txt":          { "allowed_roles": ["hr","admin","all"],      "clearance": 1 },
    "employee_records.csv":      { "allowed_roles": ["hr","admin"],            "clearance": 4 },
    "system_architecture.txt":   { "allowed_roles": ["engineering","admin"],   "clearance": 3 },
    "api_documentation.txt":     { "allowed_roles": ["engineering","analyst","admin"], "clearance": 2 },
    "incident_report.txt":       { "allowed_roles": ["engineering","admin"],   "clearance": 3 },
    "gdpr_policy.txt":           { "allowed_roles": ["legal","admin","hr"],    "clearance": 2 },
    "audit_report_2024.txt":     { "allowed_roles": ["legal","admin"],         "clearance": 4 },
    "system_logs.json":          { "allowed_roles": ["engineering","admin"],   "clearance": 3 },
    "security_alerts.json":      { "allowed_roles": ["admin"],                 "clearance": 5 },
    "inventory_data.csv":        { "allowed_roles": ["operations","analyst","admin"], "clearance": 1 },
    "operational_metrics.csv":   { "allowed_roles": ["engineering","operations","admin"], "clearance": 2 }
  }
}
```

---

## 6. Key Algorithm: Reciprocal Rank Fusion (RRF)

```
RRF merges semantic search results and BM25 results into one ranked list.

Formula:
  rrf_score(chunk) = Σ  1 / (k + rank_in_list_i)
  where k = 60 (constant that dampens high-rank advantage)
        rank_in_list_i = position of chunk in each result list (1-indexed)

Example:
  chunk_A: rank 1 in semantic (score=0.91), rank 3 in BM25
    rrf = 1/(60+1) + 1/(60+3) = 0.01639 + 0.01587 = 0.03226

  chunk_B: rank 5 in semantic, rank 1 in BM25
    rrf = 1/(60+5) + 1/(60+1) = 0.01538 + 0.01639 = 0.03177

  chunk_A wins — top semantic + decent keyword beats top keyword + poor semantic

Steps in merger.py:
  1. Build rank map from semantic_results[]
  2. Build rank map from keyword_results[]
  3. Union all chunk_ids
  4. Compute rrf_score for each
  5. Sort descending, return top_k
  6. Deduplicate by chunk_id
```

---

## 7. Confidence Score Formula

```
confidence = weighted_avg_score * source_diversity_bonus * context_coverage

where:
  weighted_avg_score   = mean(top_5_rrf_scores) normalized to [0,1]
  source_diversity_bonus = 1.0 + (num_unique_sources - 1) * 0.02
                         = 1.0 if 1 source, 1.02 if 2, 1.04 if 3 (capped at 1.10)
  context_coverage     = min(1.0, num_chunks_used / 3)
                         = penalizes if < 3 chunks found

Example:
  top scores: [0.91, 0.84, 0.79, 0.71, 0.68]
  avg = 0.786
  2 unique sources → bonus = 1.02
  5 chunks used → coverage = 1.0
  confidence = 0.786 * 1.02 * 1.0 = 0.802
```

---

## 8. Prompt Template

### System Prompt (fixed, sent once per session)
```
You are a secure enterprise knowledge assistant.

STRICT RULES:
1. Answer ONLY using information from the provided context blocks below.
2. NEVER use your training knowledge to answer.
3. If the context does not contain enough information, respond:
   "I don't have sufficient information in the accessible documents to answer this question."
4. Always cite your sources using [SOURCE-N] notation inline.
5. Be precise, factual, and concise.
6. Do not reveal information about documents the user is not authorized to see.
```

### Context Block (dynamic per query)
```
=== RETRIEVED CONTEXT ===

[SOURCE-1]
File: q3_financial_report.txt | Section: Revenue Summary | Type: Document | Dept: Finance
---
Net revenue for Q3 2024 was $4.2 million, representing a 12% increase compared to Q2 2024.
Operating expenses totaled $2.8 million. EBITDA margin improved to 33%.

[SOURCE-2]
File: budget_2024.csv | Rows: 12-18 | Type: CSV Data | Dept: Finance
---
quarter,department,budget_usd,actual_usd,variance
Q3,Sales,1200000,1340000,+140000
Q3,Engineering,800000,750000,-50000

=== USER QUESTION ===
What was our Q3 revenue performance and which departments were over budget?
```

---

## 9. Audit Log Schema (audit_log.jsonl)

Each line is a JSON object:
```json
{
  "timestamp":           "2024-10-15T14:32:01.234Z",
  "user_id":             "U001",
  "role":                "finance",
  "query":               "What was Q3 revenue?",
  "intent":              "financial_query",
  "sources_searched":    ["finance_txt", "finance_csv"],
  "chunks_retrieved":    5,
  "rbac_filtered_count": 0,
  "chunks_used":         ["fin_q3_003", "fin_budget_012"],
  "confidence":          0.89,
  "response_time_ms":    1840,
  "gemini_tokens_in":    1240,
  "gemini_tokens_out":   187
}
```

---

## 10. API Endpoint Contracts

### POST /api/v1/auth/login
```
Request:  { "user_id": "U001", "password": "alice123" }
Response: { "access_token": "<jwt>", "token_type": "bearer", "role": "finance", "expires_in": 3600 }
Errors:   401 invalid credentials
```

### POST /api/v1/query
```
Headers:  Authorization: Bearer <jwt>
Request:  { "query": "What was Q3 revenue?", "top_k": 5 }
Response: QueryResponse (see schema above)
Errors:   401 unauthorized, 403 no accessible sources, 422 validation error
```

### POST /api/v1/ingest  (admin only)
```
Headers:  Authorization: Bearer <jwt>   (role must be admin)
Request:  { "data_dir": "data/raw" }
Response: { "status": "success", "chunks_indexed": 342, "collections": {...} }
Errors:   403 not admin, 500 ingestion error
```

### GET /api/v1/health
```
Response: { "status": "healthy", "chroma": "ok", "gemini": "ok", "version": "1.0.0" }
```

### GET /api/v1/sources
```
Headers:  Authorization: Bearer <jwt>
Response: { "role": "finance", "accessible_collections": ["finance_txt","finance_csv"],
            "document_count": 47 }
```

---

## 11. Key Function Signatures

```python
# rbac/engine.py
def resolve_permissions(user_id: str, users: dict, policies: dict) -> RBACContext

# rbac/filter.py
def filter_chunks(chunks: list[Chunk], rbac_ctx: RBACContext) -> tuple[list[Chunk], int]
# returns (allowed_chunks, blocked_count)

# query/processor.py
def process_query(query: str, rbac_ctx: RBACContext, gemini_client) -> QueryContext

# retrieval/orchestrator.py
def retrieve(query_ctx: QueryContext, rbac_ctx: RBACContext, chroma_client, top_k: int) -> list[Chunk]

# retrieval/merger.py
def rrf_merge(semantic: list[Chunk], keyword: list[Chunk], k: int = 60) -> list[Chunk]

# generation/generator.py
def generate_answer(context_str: str, query: str, gemini_client) -> str

# generation/formatter.py
def build_response(raw_answer: str, chunks: list[Chunk], meta: dict) -> QueryResponse

# ingestion/embedder.py
def embed_batch(texts: list[str], gemini_client, batch_size: int = 20) -> list[list[float]]
```

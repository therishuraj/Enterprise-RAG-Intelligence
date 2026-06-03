# Trade-off Analysis
# Enterprise RAG Intelligence Platform

---

## Decision 1: Vector Store — ChromaDB vs FAISS vs Pinecone vs Weaviate

| Factor | ChromaDB | FAISS | Pinecone | Weaviate |
|---|---|---|---|---|
| Cost | Free (local) | Free (local) | Paid ($70+/mo) | Paid (hosted) |
| Metadata filtering | Built-in | Manual | Built-in | Built-in |
| Persistence | Yes (disk) | No (RAM only) | Yes (cloud) | Yes (cloud) |
| Setup complexity | Low | Low | Medium | High |
| RBAC support | Native metadata | Requires wrapper | Native metadata | Native metadata |
| Production readiness | Medium | Low | High | High |

### Decision: ChromaDB

**Why ChromaDB:**
- Metadata filtering is native and critical for RBAC. Every chunk carries `allowed_roles`
  and `clearance_level` as metadata. ChromaDB WHERE filters let us query only permitted
  chunks in a single call — no post-processing loop needed for collection-level filtering.
- Persistent on disk — survives restarts, no re-ingestion needed.
- Zero infrastructure — runs in-process, no Docker, no server.
- Free forever for local use.

**Why not FAISS:**
- FAISS stores only vectors + integer IDs. Metadata (allowed_roles, source_file) must
  be managed in a separate dict/SQLite. This means RBAC filtering requires fetching all
  top-K results then filtering in Python — fragile, harder to audit, easy to miss a field.
- No persistence out of the box — index must be saved/loaded manually.

**Why not Pinecone/Weaviate:**
- Paid services. Challenge explicitly requires free stack.
- Adds external dependency and network latency.

---

## Decision 2: LLM Provider — Gemini Free vs Ollama (local) vs OpenAI vs Mistral API

| Factor | Gemini Free | Ollama (local) | OpenAI | Mistral Free |
|---|---|---|---|---|
| Cost | Free tier | Free (hardware) | Paid | Free tier |
| Quality | High (Flash/Pro) | Medium-High | Highest | Medium |
| GPU required | No | Yes (for speed) | No | No |
| Rate limits | 15 RPM (Flash) | None | Paid tier | 1 RPM (strict) |
| Latency | ~1-2s | 5-30s (no GPU) | ~1s | ~3s |
| Context window | 1M tokens | 8-32K | 128K | 32K |

### Decision: Gemini Free API (gemini-2.0-flash + gemini-1.5-flash)

**Why Gemini:**
- Completely free with a Google AI Studio API key — no credit card required.
- gemini-2.0-flash is fast enough for query processing (intent + routing) in ~500ms.
- gemini-1.5-flash handles 1M token context window — no risk of context overflow even
  with many retrieved chunks.
- Embeddings (text-embedding-004) are also free, keeping the entire stack on one provider.
- Quality is production-grade for RAG grounding tasks.

**Why not Ollama:**
- Requires a local GPU for acceptable speed. Without GPU, 7B models take 15-30 seconds
  per query — unacceptable for a demo. Running on CPU negates the "production-grade" feel.
- Model download is 4-8GB per model, inconvenient for setup.

**Why not OpenAI:**
- Paid. GPT-4o requires billing. Not free.

**Why not Mistral free:**
- Rate limit of 1 request per minute on free tier — unusable for a demo with multiple queries.

---

## Decision 3: Embeddings — Gemini text-embedding-004 vs sentence-transformers vs OpenAI

| Factor | Gemini embedding-004 | sentence-transformers | OpenAI ada-002 |
|---|---|---|---|
| Cost | Free | Free (local) | Paid |
| Dimensions | 768 | 384-768 | 1536 |
| Speed | API (~200ms/batch) | Local (~50ms/batch) | API (~300ms/batch) |
| Quality | High | Medium-High | High |
| Consistency with LLM | Same provider | Different provider | Different provider |
| Setup | API key only | Download model (~90MB) | API key + billing |

### Decision: Gemini text-embedding-004

**Why Gemini embeddings:**
- Free, same provider as LLM — consistent semantic space between embeddings and generation.
- No model download required — clean setup with just an API key.
- 768 dimensions is the sweet spot: good quality, ChromaDB handles it efficiently.

**Why not sentence-transformers:**
- Good alternative, but requires downloading model files (~90-440MB depending on model).
- Slightly lower quality on domain-specific enterprise text.
- If Gemini API is already required for the LLM, adding a second dependency for embeddings
  adds setup friction with no cost benefit.

**Trade-off acknowledged:**
- Gemini embedding API has rate limits (1500 RPD free tier). For large ingestion runs
  we batch calls with a 1-second delay between batches of 20 chunks. For >10K chunks,
  sentence-transformers local would be faster at ingestion time.

---

## Decision 4: Search Strategy — Hybrid (Semantic + BM25) vs Pure Semantic vs Pure Keyword

| Factor | Hybrid (RRF) | Pure Semantic | Pure Keyword (BM25) |
|---|---|---|---|
| Exact term matching | Yes (BM25) | Weak | Strong |
| Conceptual matching | Yes (semantic) | Strong | Weak |
| Date / ID / name recall | High | Medium | High |
| Complexity | Medium | Low | Low |
| Latency overhead | +100-200ms | Baseline | Baseline |

### Decision: Hybrid Search with RRF (Reciprocal Rank Fusion)

**Why hybrid:**
- Enterprise queries frequently mix conceptual questions ("what is our leave policy?") with
  exact lookups ("show Q3 2024 EBITDA"). Pure semantic struggles with exact terms, dates,
  employee IDs, and product codes that don't have semantic neighbors.
- BM25 is deterministic and fast — no API call needed, pure Python (rank_bm25 library).
- RRF is a proven, simple fusion method. No learnable parameters, no training required.
  Works well across mismatched score scales (cosine similarity vs BM25 TF-IDF scores).

**Why not pure semantic:**
- A query like "find incident INC-2024-0047" would fail semantic search because the
  incident ID has no semantic meaning. BM25 catches exact string matches reliably.

**Why not pure keyword:**
- "What were our key challenges last quarter?" has no exact keywords to match in docs
  that say "primary obstacles in Q3 were...". Semantic search handles paraphrase.

---

## Decision 5: Auth — JWT vs Session-Based vs API Keys vs OAuth2

| Factor | JWT | Session | API Keys | OAuth2 |
|---|---|---|---|---|
| Stateless | Yes | No | Yes | No |
| Role in token | Yes | Via session store | No | Via token |
| Revocation | Hard (need blacklist) | Easy | Easy | Easy |
| Complexity | Low | Medium | Low | High |
| Production fit | Good | Good | Limited | Best |

### Decision: JWT (JSON Web Tokens)

**Why JWT:**
- Stateless — role is embedded in the token payload. RBAC engine reads role directly from
  the decoded token without a database lookup on every request.
- No session store infrastructure needed (no Redis, no DB session table).
- Standard Bearer token pattern works out of the box with FastAPI's dependency injection.
- For a demo/hackathon scope, the inability to revoke tokens is acceptable. Tokens expire
  in 1 hour.

**Why not OAuth2:**
- OAuth2 is the production-correct answer for a real enterprise system. However, it requires
  an authorization server (Keycloak, Auth0, etc.) — additional infrastructure that is either
  paid or complex to self-host. Out of scope for this challenge.

**Production note:**
- In a real deployment, JWT would be paired with a token blacklist (Redis SET) for logout,
  and OAuth2 + OIDC would replace the custom login endpoint entirely.

---

## Decision 6: API Framework — FastAPI vs Flask vs Django vs Starlette

| Factor | FastAPI | Flask | Django | Starlette |
|---|---|---|---|---|
| Async support | Native | Via extensions | Limited | Native |
| Auto docs (Swagger) | Built-in | Manual | DRF only | Manual |
| Pydantic validation | Built-in | Manual | Serializers | Manual |
| Learning curve | Low | Very low | Medium | Low |
| Production readiness | High | Medium | High | Medium |

### Decision: FastAPI

**Why FastAPI:**
- Auto-generated Swagger UI at /docs — judges and evaluators can test the API immediately
  without writing curl commands.
- Pydantic v2 validation is built-in — all request/response schemas are type-safe with
  zero boilerplate. Invalid queries return descriptive 422 errors automatically.
- Native async — Gemini API calls are all async, so the server can handle concurrent
  requests without thread blocking.
- Dependency injection pattern makes JWT middleware clean and testable.

**Why not Flask:**
- No native async. Gemini API calls would block the thread.
- No auto docs. No built-in request validation.

**Why not Django:**
- Too heavy. Django ORM, admin, templates — none of which are needed for a pure API service.
  Boot time and complexity far exceed what this project requires.

---

## Decision 7: RBAC Enforcement — Pre-Query Only vs Post-Retrieval Only vs Dual Layer

| Approach | Speed | Security | Granularity |
|---|---|---|---|
| Pre-query only | Fast | Coarse — collection level | Role → collection |
| Post-retrieval only | Slower | Fine — chunk level | Role → document |
| Dual layer (both) | Fast + precise | Defense in depth | Both |

### Decision: Dual Layer RBAC

**Why dual:**
- Pre-query (Zone 2) is a fast gate: if a finance user queries "show me HR salaries",
  the hr_txt collection is never touched at all. Zero vector DB calls, zero cost.
- Post-retrieval (Zone 4) catches intra-collection restrictions: the finance collection
  has `expense_records.csv` which is clearance level 3 (exec only). A clearance-2 finance
  analyst retrieves the collection but the exec chunk is stripped before it reaches Gemini.
- Defense in depth: if a bug in Zone 2 accidentally grants access to a collection,
  Zone 4 still enforces document-level rules. Two independent checks.

**Why not pre-query only:**
- Cannot enforce document-level clearance (e.g. "all finance docs except exec salary sheet").
  All documents in a collection would be treated identically.

**Why not post-retrieval only:**
- Every query would hit every collection, even ones the user has no right to see.
  This is wasteful (unnecessary API calls) and leaks collection existence information
  (the system knows the user tried to access HR data even if it strips the results).

---

## Summary: Final Stack Choices

| Component | Chosen | Runner-Up | Key Reason for Choice |
|---|---|---|---|
| Vector Store | ChromaDB | FAISS | Native metadata filtering for RBAC |
| LLM | Gemini Free | Ollama | Free, no GPU, fast |
| Embeddings | Gemini text-embedding-004 | sentence-transformers | Free, same provider, no download |
| Search | Hybrid (Semantic + BM25 + RRF) | Pure Semantic | Better recall on exact enterprise terms |
| Auth | JWT | OAuth2 | No auth server infra needed |
| API | FastAPI | Flask | Auto docs, async, Pydantic built-in |
| RBAC | Dual Layer | Pre-query only | Defense in depth, document-level control |

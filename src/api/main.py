import time
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.api.schemas import (
    LoginRequest, LoginResponse, QueryRequest, QueryResponse,
    IngestRequest, HealthResponse, SourcesResponse,
)
from src.api.middleware import get_current_user, require_admin
from src.utils.auth import authenticate_user, create_token
from src.utils.logger import log_query
from src.utils.config import DATA_DIR
from src.rbac.engine import resolve_permissions
from src.query.processor import process_query
from src.retrieval.orchestrator import retrieve
from src.generation.context_builder import build_context
from src.generation.generator import generate_answer
from src.generation.formatter import format_response
from src.vector_store.store import get_collection_count
from src.utils.config import COLLECTIONS

app = FastAPI(
    title="Enterprise RAG Intelligence API",
    description="Secure context-aware RAG with RBAC enforcement",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/v1/auth/login", response_model=LoginResponse)
def login(req: LoginRequest):
    user = authenticate_user(req.user_id, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_token(req.user_id, user["role"])
    return LoginResponse(
        access_token=token,
        role=user["role"],
        user_name=user["name"],
    )


@app.post("/api/v1/query", response_model=QueryResponse)
def query(req: QueryRequest, current_user: dict = Depends(get_current_user)):
    start = time.time()
    user_id = current_user["user_id"]

    rbac_ctx = resolve_permissions(user_id)

    if not rbac_ctx.allowed_collections:
        raise HTTPException(status_code=403, detail="No accessible data sources for your role")

    query_ctx = process_query(req.query, rbac_ctx)
    chunks, rbac_filtered = retrieve(query_ctx, rbac_ctx, top_k=req.top_k)

    if not chunks:
        answer = "I don't have sufficient information in the accessible documents to answer this question."
        response = format_response(answer, [], query_ctx, rbac_filtered, start)
    else:
        context_str = build_context(chunks)
        answer = generate_answer(context_str, req.query)
        response = format_response(answer, chunks, query_ctx, rbac_filtered, start)

    log_query({
        "user_id": user_id,
        "role": rbac_ctx.user.role,
        "query": req.query,
        "intent": query_ctx.intent,
        "sources_searched": query_ctx.target_collections,
        "chunks_retrieved": len(chunks),
        "rbac_filtered_count": rbac_filtered,
        "confidence": response["confidence"],
        "response_time_ms": response["response_time_ms"],
    })

    return response


@app.post("/api/v1/ingest")
def ingest(req: IngestRequest, current_user: dict = Depends(require_admin)):
    from scripts.ingest import run_ingestion
    data_dir = req.data_dir or DATA_DIR
    result = run_ingestion(data_dir)
    return {"status": "success", **result}


@app.get("/api/v1/health", response_model=HealthResponse)
def health():
    chroma_ok = "ok"
    try:
        get_collection_count(COLLECTIONS[0])
    except Exception:
        chroma_ok = "error"

    return HealthResponse(status="healthy", chroma=chroma_ok, gemini="ok")


@app.get("/api/v1/sources", response_model=SourcesResponse)
def sources(current_user: dict = Depends(get_current_user)):
    rbac_ctx = resolve_permissions(current_user["user_id"])
    total = sum(get_collection_count(c) for c in rbac_ctx.allowed_collections)
    return SourcesResponse(
        role=rbac_ctx.user.role,
        accessible_collections=rbac_ctx.allowed_collections,
        document_count=total,
    )


@app.get("/api/v1/users")
def list_users(current_user: dict = Depends(require_admin)):
    import json
    from pathlib import Path
    from src.utils.config import USERS_PATH
    users = json.loads(Path(USERS_PATH).read_text())
    return [
        {"user_id": uid, "name": u["name"], "role": u["role"], "dept": u["dept"]}
        for uid, u in users.items()
    ]

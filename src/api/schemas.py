from pydantic import BaseModel, Field
from typing import Optional


class LoginRequest(BaseModel):
    user_id: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_name: str
    expires_in: int = 3600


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
    confidence: float
    intent: str
    entities: dict
    sources_searched: list[str]
    rbac_filtered_count: int
    retrieval_trace: list[RetrievalTrace]
    response_time_ms: int


class IngestRequest(BaseModel):
    data_dir: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    chroma: str
    gemini: str
    version: str = "1.0.0"


class SourcesResponse(BaseModel):
    role: str
    accessible_collections: list[str]
    document_count: int

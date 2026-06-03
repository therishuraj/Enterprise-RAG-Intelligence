from src.ingestion.embedder import embed_query
from src.retrieval.semantic import semantic_search
from src.retrieval.keyword import bm25_search
from src.retrieval.merger import rrf_merge
from src.rbac.filter import filter_chunks
from src.query.processor import QueryContext
from src.rbac.engine import RBACContext


def retrieve(query_ctx: QueryContext, rbac_ctx: RBACContext, top_k: int = 5) -> tuple:
    collections = query_ctx.target_collections
    if not collections:
        return [], 0

    query_embedding = embed_query(query_ctx.enriched_query)
    semantic_results = semantic_search(query_embedding, collections, top_k=top_k * 2)
    keyword_results = bm25_search(query_ctx.enriched_query, collections, top_k=top_k * 2)

    merged = rrf_merge(semantic_results, keyword_results, top_k=top_k * 3)
    filtered, blocked_count = filter_chunks(merged, rbac_ctx)

    return filtered[:top_k], blocked_count

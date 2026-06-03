import time


def compute_confidence(chunks: list) -> float:
    if not chunks:
        return 0.0
    scores = [c.get("score", 0) for c in chunks]
    avg_score = sum(scores) / len(scores)
    unique_sources = len({c.get("metadata", {}).get("source_file", "") for c in chunks})
    diversity_bonus = 1.0 + (unique_sources - 1) * 0.02
    coverage = min(1.0, len(chunks) / 3.0)
    confidence = avg_score * min(diversity_bonus, 1.10) * coverage
    return round(min(1.0, max(0.0, confidence)), 3)


def format_response(
    raw_answer: str,
    chunks: list,
    query_ctx,
    rbac_filtered_count: int,
    start_time: float,
) -> dict:
    sources = []
    trace = []

    for chunk in chunks:
        meta = chunk.get("metadata", {})
        sources.append({
            "file": meta.get("source_file", "unknown"),
            "chunk_id": chunk.get("chunk_id", ""),
            "doc_type": meta.get("doc_type", "unknown"),
            "snippet": chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"],
            "relevance_score": round(chunk.get("score", 0), 4),
            "page_or_row": meta.get("page_or_row", ""),
        })
        trace.append({
            "chunk_id": chunk.get("chunk_id", ""),
            "score": round(chunk.get("score", 0), 4),
            "source": meta.get("source_file", "unknown"),
            "collection": chunk.get("collection", "unknown"),
        })

    return {
        "answer": raw_answer,
        "sources": sources,
        "confidence": compute_confidence(chunks),
        "intent": query_ctx.intent,
        "entities": query_ctx.entities,
        "sources_searched": query_ctx.target_collections,
        "rbac_filtered_count": rbac_filtered_count,
        "retrieval_trace": trace,
        "response_time_ms": int((time.time() - start_time) * 1000),
    }

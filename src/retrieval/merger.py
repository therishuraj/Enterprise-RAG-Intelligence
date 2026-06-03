from src.utils.config import RRF_K


def rrf_merge(semantic: list, keyword: list, top_k: int = 5) -> list:
    chunk_map = {}

    for rank, chunk in enumerate(semantic):
        cid = chunk["chunk_id"]
        chunk_map[cid] = chunk.copy()
        chunk_map[cid]["rrf_score"] = 1.0 / (RRF_K + rank + 1)

    for rank, chunk in enumerate(keyword):
        cid = chunk["chunk_id"]
        rrf_contribution = 1.0 / (RRF_K + rank + 1)
        if cid in chunk_map:
            chunk_map[cid]["rrf_score"] += rrf_contribution
        else:
            c = chunk.copy()
            c["rrf_score"] = rrf_contribution
            chunk_map[cid] = c

    merged = sorted(chunk_map.values(), key=lambda x: x["rrf_score"], reverse=True)
    for c in merged:
        c["score"] = c.pop("rrf_score")
    return merged[:top_k]

from src.utils.config import GEMINI_EMBEDDING_MODEL
from src.vector_store.store import get_collection


def semantic_search(query_embedding: list, collection_names: list, top_k: int = 5) -> list:
    results = []
    for col_name in collection_names:
        try:
            collection = get_collection(col_name)
            if collection.count() == 0:
                continue
            res = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, collection.count()),
                include=["documents", "metadatas", "distances"],
            )
            for i, doc_id in enumerate(res["ids"][0]):
                score = 1 - res["distances"][0][i]
                results.append({
                    "chunk_id": doc_id,
                    "text": res["documents"][0][i],
                    "metadata": res["metadatas"][0][i],
                    "score": max(0.0, score),
                    "collection": col_name,
                    "search_type": "semantic",
                })
        except Exception:
            continue
    return results

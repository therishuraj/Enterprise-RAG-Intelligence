from rank_bm25 import BM25Okapi
from src.vector_store.store import get_collection


def bm25_search(query_text: str, collection_names: list, top_k: int = 5) -> list:
    results = []
    query_tokens = query_text.lower().split()

    for col_name in collection_names:
        try:
            collection = get_collection(col_name)
            count = collection.count()
            if count == 0:
                continue

            all_docs = collection.get(include=["documents", "metadatas"])
            ids = all_docs["ids"]
            docs = all_docs["documents"]
            metas = all_docs["metadatas"]

            tokenized = [d.lower().split() for d in docs]
            bm25 = BM25Okapi(tokenized)
            scores = bm25.get_scores(query_tokens)

            top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

            for rank, idx in enumerate(top_indices):
                if scores[idx] > 0:
                    results.append({
                        "chunk_id": ids[idx],
                        "text": docs[idx],
                        "metadata": metas[idx],
                        "score": float(scores[idx]),
                        "collection": col_name,
                        "search_type": "keyword",
                    })
        except Exception:
            continue

    return results

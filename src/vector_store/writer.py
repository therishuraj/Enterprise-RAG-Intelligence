from src.vector_store.store import get_collection


def upsert_chunks(collection_name: str, chunk_docs: list) -> int:
    collection = get_collection(collection_name)
    if not chunk_docs:
        return 0

    ids = [c["id"] for c in chunk_docs]
    documents = [c["text"] for c in chunk_docs]
    embeddings = [c["embedding"] for c in chunk_docs]
    metadatas = [c["metadata"] for c in chunk_docs]

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(chunk_docs)

import chromadb
from src.utils.config import CHROMA_DB_PATH

_client = None


def get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    return _client


def get_collection(name: str):
    return get_client().get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"}
    )


def get_collection_count(name: str) -> int:
    try:
        return get_collection(name).count()
    except Exception:
        return 0

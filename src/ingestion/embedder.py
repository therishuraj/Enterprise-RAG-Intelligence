import time
from google import genai
from google.genai import types
from src.utils.config import GEMINI_API_KEY, GEMINI_EMBEDDING_MODEL, EMBEDDING_BATCH_SIZE

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def embed_batch(texts: list) -> list:
    client = get_client()
    all_embeddings = []
    for i in range(0, len(texts), EMBEDDING_BATCH_SIZE):
        batch = texts[i: i + EMBEDDING_BATCH_SIZE]
        for text in batch:
            result = client.models.embed_content(
                model=GEMINI_EMBEDDING_MODEL,
                contents=text,
            )
            all_embeddings.append(result.embeddings[0].values)
        if i + EMBEDDING_BATCH_SIZE < len(texts):
            time.sleep(1)
    return all_embeddings


def embed_query(text: str) -> list:
    client = get_client()
    result = client.models.embed_content(
        model=GEMINI_EMBEDDING_MODEL,
        contents=text,
    )
    return result.embeddings[0].values

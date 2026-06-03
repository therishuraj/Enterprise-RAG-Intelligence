from google import genai
from src.utils.config import (
    GEMINI_API_KEY, GEMINI_GENERATION_MODEL,
    GENERATION_TEMPERATURE, GENERATION_MAX_TOKENS,
)
from src.generation.context_builder import SYSTEM_PROMPT

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def generate_answer(context_str: str, query: str) -> str:
    prompt = f"{SYSTEM_PROMPT}\n\n{context_str}\n\n=== USER QUESTION ===\n{query}"
    client = get_client()
    response = client.models.generate_content(
        model=GEMINI_GENERATION_MODEL,
        contents=prompt,
    )
    return response.text.strip()

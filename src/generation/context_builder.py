def build_context(chunks: list) -> str:
    if not chunks:
        return "No relevant context found."

    parts = ["=== RETRIEVED CONTEXT ===\n"]
    for i, chunk in enumerate(chunks, 1):
        meta = chunk.get("metadata", {})
        source = meta.get("source_file", "unknown")
        doc_type = meta.get("doc_type", "unknown")
        dept = meta.get("dept", "unknown")
        page_or_row = meta.get("page_or_row", "")
        score = chunk.get("score", 0)

        parts.append(
            f"[SOURCE-{i}]\n"
            f"File: {source} | Type: {doc_type} | Dept: {dept} | Location: {page_or_row} | Relevance: {score:.3f}\n"
            f"---\n"
            f"{chunk['text']}\n"
        )

    return "\n".join(parts)


SYSTEM_PROMPT = """You are a secure enterprise knowledge assistant.

STRICT RULES:
1. Answer ONLY using information from the provided context blocks.
2. NEVER use your training knowledge or make up information.
3. If context is insufficient, respond: "I don't have sufficient information in the accessible documents to answer this question."
4. Always cite sources using [SOURCE-N] notation inline in your answer.
5. Be precise, factual, and concise.
6. Do not reveal information about documents the user is not authorized to see.
7. If asked about sensitive topics outside your context, decline politely."""

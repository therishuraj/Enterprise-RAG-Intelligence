import re


def chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> list:
    text = re.sub(r'\n{3,}', '\n\n', text.strip())
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        if end >= len(words):
            break
        start = end - overlap
    return chunks


def chunk_csv_text(text: str, rows_per_chunk: int = 10) -> list:
    lines = [l for l in text.strip().split("\n") if l.strip()]
    if not lines:
        return []
    header = lines[0]
    data_lines = lines[1:]
    chunks = []
    for i in range(0, len(data_lines), rows_per_chunk):
        batch = data_lines[i: i + rows_per_chunk]
        chunk = header + "\n" + "\n".join(batch)
        chunks.append(chunk)
    return chunks

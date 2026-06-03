#!/usr/bin/env python3
"""
Ingestion pipeline — run once to parse, chunk, embed, and store all data.
Usage: python scripts/ingest.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path
from src.ingestion.parsers import detect_and_parse
from src.ingestion.chunker import chunk_text, chunk_csv_text
from src.ingestion.tagger import tag_chunks, make_chunk_id
from src.ingestion.embedder import embed_batch
from src.vector_store.writer import upsert_chunks
from src.utils.config import DATA_DIR, CHUNK_SIZE, CHUNK_OVERLAP

DEPT_COLLECTION_MAP = {
    "finance":     {"txt": "finance_txt",     "csv": "finance_csv"},
    "hr":          {"txt": "hr_txt",          "csv": "hr_txt"},
    "engineering": {"txt": "engineering_txt", "json": "engineering_txt"},
    "compliance":  {"txt": "compliance_txt"},
    "logs":        {"json": "logs_json"},
    "operations":  {"csv": "operations_csv"},
}


def run_ingestion(data_dir: str = DATA_DIR) -> dict:
    raw_path = Path(data_dir)
    total_chunks = 0
    collection_counts = {}

    for dept_dir in sorted(raw_path.iterdir()):
        if not dept_dir.is_dir():
            continue
        dept = dept_dir.name
        col_map = DEPT_COLLECTION_MAP.get(dept, {})
        if not col_map:
            print(f"  Skipping unknown dept: {dept}")
            continue

        print(f"\nProcessing dept: {dept}")
        for file_path in sorted(dept_dir.iterdir()):
            if not file_path.is_file():
                continue

            print(f"  Parsing: {file_path.name}")
            text, doc_type = detect_and_parse(str(file_path))
            collection_name = col_map.get(doc_type)
            if not collection_name:
                collection_name = col_map.get("txt", list(col_map.values())[0])

            if doc_type == "csv":
                chunks = chunk_csv_text(text)
            else:
                chunks = chunk_text(text, CHUNK_SIZE, CHUNK_OVERLAP)

            if not chunks:
                print(f"    No chunks produced, skipping.")
                continue

            tagged = tag_chunks(chunks, file_path.name, doc_type, dept)
            texts = [t["text"] for t in tagged]

            print(f"    Embedding {len(texts)} chunks...")
            embeddings = embed_batch(texts)

            chunk_docs = []
            for i, (tagged_chunk, emb) in enumerate(zip(tagged, embeddings)):
                chunk_docs.append({
                    "id": make_chunk_id(dept, file_path.name, i),
                    "text": tagged_chunk["text"],
                    "embedding": emb,
                    "metadata": tagged_chunk["metadata"],
                })

            count = upsert_chunks(collection_name, chunk_docs)
            collection_counts[collection_name] = collection_counts.get(collection_name, 0) + count
            total_chunks += count
            print(f"    Stored {count} chunks in '{collection_name}'")

    print(f"\nIngestion complete: {total_chunks} total chunks across {len(collection_counts)} collections")
    return {"chunks_indexed": total_chunks, "collections": collection_counts}


if __name__ == "__main__":
    run_ingestion()

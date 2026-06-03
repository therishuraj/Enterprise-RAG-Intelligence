import json
from pathlib import Path
from src.utils.config import ACCESS_POLICIES_PATH


def load_policies() -> dict:
    return json.loads(Path(ACCESS_POLICIES_PATH).read_text())


def tag_chunks(chunks: list, source_file: str, doc_type: str, dept: str) -> list:
    policies = load_policies()
    doc_policy = policies["document_clearance"].get(source_file, {})
    allowed_roles = doc_policy.get("allowed_roles", ["admin"])
    clearance = doc_policy.get("clearance", 3)

    tagged = []
    for i, chunk_text in enumerate(chunks):
        tagged.append({
            "text": chunk_text,
            "metadata": {
                "source_file": source_file,
                "doc_type": doc_type,
                "dept": dept,
                "allowed_roles": ",".join(allowed_roles),
                "clearance_level": clearance,
                "chunk_index": i,
                "page_or_row": f"chunk_{i}",
            }
        })
    return tagged


def make_chunk_id(dept: str, source_file: str, index: int) -> str:
    base = source_file.replace(".", "_").replace(" ", "_")
    return f"{dept}_{base}_{index:04d}"

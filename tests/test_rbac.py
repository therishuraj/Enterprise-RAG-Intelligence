import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.rbac.engine import resolve_permissions
from src.rbac.filter import filter_chunks


def test_finance_permissions():
    ctx = resolve_permissions("U001")
    assert ctx.user.role == "finance"
    assert "finance_txt" in ctx.allowed_collections
    assert "hr_txt" not in ctx.allowed_collections


def test_admin_permissions():
    ctx = resolve_permissions("U004")
    assert ctx.user.role == "admin"
    assert len(ctx.allowed_collections) == 7


def test_rbac_filter_blocks_high_clearance():
    ctx = resolve_permissions("U001")  # finance, clearance 2
    chunks = [
        {"chunk_id": "c1", "text": "public info", "score": 0.9, "metadata": {"allowed_roles": "finance,admin", "clearance_level": 2}},
        {"chunk_id": "c2", "text": "exec only",   "score": 0.8, "metadata": {"allowed_roles": "finance,admin", "clearance_level": 3}},
    ]
    allowed, blocked = filter_chunks(chunks, ctx)
    assert len(allowed) == 1
    assert blocked == 1
    assert allowed[0]["chunk_id"] == "c1"


def test_rbac_filter_blocks_wrong_role():
    ctx = resolve_permissions("U002")  # hr, clearance 2
    chunks = [
        {"chunk_id": "c1", "text": "finance doc", "score": 0.9, "metadata": {"allowed_roles": "finance,admin", "clearance_level": 2}},
        {"chunk_id": "c2", "text": "hr doc",      "score": 0.8, "metadata": {"allowed_roles": "hr,admin",      "clearance_level": 1}},
    ]
    allowed, blocked = filter_chunks(chunks, ctx)
    assert len(allowed) == 1
    assert allowed[0]["chunk_id"] == "c2"


def test_merger_rrf():
    from src.retrieval.merger import rrf_merge
    semantic = [
        {"chunk_id": "A", "text": "a", "score": 0.9, "metadata": {}, "collection": "x"},
        {"chunk_id": "B", "text": "b", "score": 0.7, "metadata": {}, "collection": "x"},
    ]
    keyword = [
        {"chunk_id": "B", "text": "b", "score": 5.0, "metadata": {}, "collection": "x"},
        {"chunk_id": "C", "text": "c", "score": 3.0, "metadata": {}, "collection": "x"},
    ]
    merged = rrf_merge(semantic, keyword, top_k=3)
    assert len(merged) == 3
    ids = [c["chunk_id"] for c in merged]
    assert "B" in ids


def test_confidence_score():
    from src.generation.formatter import compute_confidence
    chunks = [
        {"score": 0.9, "metadata": {"source_file": "a.txt"}},
        {"score": 0.8, "metadata": {"source_file": "b.csv"}},
        {"score": 0.7, "metadata": {"source_file": "a.txt"}},
    ]
    conf = compute_confidence(chunks)
    assert 0.0 < conf <= 1.0

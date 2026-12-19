from rag.core.schema import KnowledgeUnit
from rag.eval.metrics import hit_at_k, reciprocal_rank


def _unit(text: str) -> KnowledgeUnit:
    return KnowledgeUnit(
        unit_id=text,
        course_code="IT003",
        source_path="x",
        doc_kind="document",
        modality="text",
        text=text,
    )


def test_hit_and_mrr_use_gold_phrase():
    units = [_unit("không liên quan"), _unit("Stack dùng LIFO")]
    assert hit_at_k(units, ["LIFO"], 1) == 0.0
    assert hit_at_k(units, ["LIFO"], 2) == 1.0
    assert reciprocal_rank(units, ["LIFO"]) == 0.5

"""Run the planned QA flow on a small course subset and print every stage."""

from __future__ import annotations

from collections.abc import Callable

from rag.core.schema import KnowledgeUnit
from rag.generate.answer import REFUSAL, answer_question
from rag.index.embed import index_id_for
from rag.index.store import IndexStore
from rag.models.hub import ModelHub
from rag.retrieve.search import BM25, dense_search, rrf, split_corpus

Progress = Callable[[str], None]


def _units(store: IndexStore, courses: list[str]) -> list[KnowledgeUnit]:
    wanted = set(courses)
    return [unit for unit, _ in store.units() if unit.course_code in wanted and unit.text.strip()]


def _show(log: Progress, title: str, hits: list[tuple[KnowledgeUnit, float]], n: int = 5) -> None:
    log(title)
    if not hits:
        log("  (không có kết quả)")
        return
    for rank, (unit, score) in enumerate(hits[:n], start=1):
        snippet = " ".join(unit.text.split())[:110]
        log(
            f"  {rank}. {score:.3f} {unit.course_code} {unit.modality} "
            f"{unit.source_path}: {snippet}"
        )


async def ask(
    store: IndexStore,
    hub: ModelHub,
    question: str,
    courses: list[str],
    progress: Progress | None = None,
) -> str:
    log = progress or (lambda _message: None)
    log(f"Câu hỏi: {question}")
    units = _units(store, courses)
    log(f"Kho demo: {len(units)} đơn vị có chữ thuộc {', '.join(courses)}")

    log("R1 BM25...")
    bm25_hits = BM25(units).search(question, k=30)
    _show(log, "Top BM25", bm25_hits)

    log("R2 dense: đang embedding câu hỏi...")
    [query_vector] = await hub.embedder().aembed_queries([question])
    index_id = index_id_for(hub.spec("embedding"))
    corpus = [
        (unit, vector) for unit, vector in store.vectors_for(index_id, courses) if unit.text.strip()
    ]
    text_corpus, visual_corpus = split_corpus(corpus)
    log(f"Dense text: {len(text_corpus)} vector; visual: {len(visual_corpus)} vector")
    dense_hits = dense_search(query_vector, text_corpus, k=30)
    _show(log, "Top dense", dense_hits)
    visual_hits = dense_search(query_vector, visual_corpus, k=30)
    _show(log, "Top visual", visual_hits)

    log("R3 hybrid RRF...")
    fused = rrf(
        [
            [unit for unit, _ in bm25_hits],
            [unit for unit, _ in dense_hits],
            [unit for unit, _ in visual_hits],
        ],
        k=30,
    )
    _show(log, "Top hybrid", fused)

    log("R4 rerank...")
    candidates = [unit for unit, _ in fused[:20]]
    ranked = await hub.reranker().arerank(question, [unit.text for unit in candidates])
    reranked = [(candidates[hit.index], hit.score) for hit in ranked]
    _show(log, "Top sau rerank", reranked)

    chosen = [unit for unit, score in reranked[:8] if score >= 0.2]
    if not chosen:
        log("Từ chối: điểm rerank cao nhất dưới ngưỡng 0.2")
        log(REFUSAL)
        return REFUSAL
    log("Đang sinh câu trả lời có trích dẫn...")
    answer = await answer_question(hub, question, chosen)
    log("Câu trả lời:")
    log(answer)
    log("Nguồn dùng để sinh:")
    for index, unit in enumerate(chosen, start=1):
        log(f"  [{index}] {unit.source_path}")
    return answer

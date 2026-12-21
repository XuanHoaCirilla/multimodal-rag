"""Retrieval metrics against gold phrases and gold unit ids."""

from __future__ import annotations

import math

from rag.core.schema import KnowledgeUnit


def is_relevant(unit: KnowledgeUnit, phrases: list[str], gold_ids: list[str] | None = None) -> bool:
    if gold_ids and unit.unit_id in gold_ids:
        return True
    return _matches(unit, phrases)


def hit_at_k(
    units: list[KnowledgeUnit],
    phrases: list[str],
    k: int,
    gold_ids: list[str] | None = None,
) -> float:
    if not phrases and not gold_ids:
        return 0.0
    window = units[:k]
    return 1.0 if any(is_relevant(unit, phrases, gold_ids) for unit in window) else 0.0


def reciprocal_rank(
    units: list[KnowledgeUnit],
    phrases: list[str],
    gold_ids: list[str] | None = None,
) -> float:
    for rank, unit in enumerate(units, start=1):
        if is_relevant(unit, phrases, gold_ids):
            return 1.0 / rank
    return 0.0


def precision_at_k(
    units: list[KnowledgeUnit],
    phrases: list[str],
    k: int,
    gold_ids: list[str] | None = None,
) -> float:
    if k <= 0:
        return 0.0
    window = units[:k]
    return sum(is_relevant(unit, phrases, gold_ids) for unit in window) / k


def recall_at_k(
    units: list[KnowledgeUnit],
    phrases: list[str],
    k: int,
    relevant_total: int,
    gold_ids: list[str] | None = None,
) -> float:
    if relevant_total <= 0:
        return 0.0
    found = sum(is_relevant(unit, phrases, gold_ids) for unit in units[:k])
    return min(found / relevant_total, 1.0)


def ndcg_at_k(
    units: list[KnowledgeUnit],
    phrases: list[str],
    k: int,
    relevant_total: int,
    gold_ids: list[str] | None = None,
) -> float:
    gains = [1.0 if is_relevant(unit, phrases, gold_ids) else 0.0 for unit in units[:k]]
    dcg = sum(gain / math.log2(rank + 1) for rank, gain in enumerate(gains, start=1))
    ideal_count = min(k, max(relevant_total, 0))
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return dcg / idcg if idcg else 0.0


def _matches(unit: KnowledgeUnit, phrases: list[str]) -> bool:
    text = unit.text
    return any(phrase.lower() in text.lower() for phrase in phrases)

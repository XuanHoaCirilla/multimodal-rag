"""Retrieval metrics against gold phrases."""

from __future__ import annotations

from rag.core.schema import KnowledgeUnit


def hit_at_k(units: list[KnowledgeUnit], phrases: list[str], k: int) -> float:
    if not phrases:
        return 0.0
    window = units[:k]
    return 1.0 if any(_matches(unit, phrases) for unit in window) else 0.0


def reciprocal_rank(units: list[KnowledgeUnit], phrases: list[str]) -> float:
    for rank, unit in enumerate(units, start=1):
        if _matches(unit, phrases):
            return 1.0 / rank
    return 0.0


def _matches(unit: KnowledgeUnit, phrases: list[str]) -> bool:
    text = unit.text
    return any(phrase.lower() in text.lower() for phrase in phrases)

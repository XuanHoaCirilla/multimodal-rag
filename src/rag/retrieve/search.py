"""BM25, dense search and reciprocal-rank fusion over checkpointed units."""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

from rag.core.schema import KnowledgeUnit

_TOKEN = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25:
    def __init__(self, units: list[KnowledgeUnit], k1: float = 1.5, b: float = 0.75):
        self.units = units
        self.k1 = k1
        self.b = b
        self.docs = [tokenize(unit.text) for unit in units]
        self.doc_len = [len(doc) or 1 for doc in self.docs]
        self.avgdl = sum(self.doc_len) / max(len(self.doc_len), 1)
        self.df: Counter[str] = Counter()
        for doc in self.docs:
            self.df.update(set(doc))
        self.n = len(self.docs)

    def search(self, query: str, k: int = 30) -> list[tuple[KnowledgeUnit, float]]:
        tokens = tokenize(query)
        scores = []
        for index, doc in enumerate(self.docs):
            tf = Counter(doc)
            score = 0.0
            for token in tokens:
                if token not in tf:
                    continue
                idf = math.log(1 + (self.n - self.df[token] + 0.5) / (self.df[token] + 0.5))
                freq = tf[token]
                denom = freq + self.k1 * (1 - self.b + self.b * self.doc_len[index] / self.avgdl)
                score += idf * (freq * (self.k1 + 1)) / denom
            if score > 0:
                scores.append((self.units[index], score))
        scores.sort(key=lambda item: item[1], reverse=True)
        return scores[:k]


VISUAL_MODALITIES = {"image", "page_image", "keyframe"}


def split_corpus(
    corpus: list[tuple[KnowledgeUnit, list[float]]],
) -> tuple[list[tuple[KnowledgeUnit, list[float]]], list[tuple[KnowledgeUnit, list[float]]]]:
    text = [item for item in corpus if item[0].modality not in VISUAL_MODALITIES]
    visual = [item for item in corpus if item[0].modality in VISUAL_MODALITIES]
    return text, visual


def dense_search(
    query_vector: list[float],
    corpus: list[tuple[KnowledgeUnit, list[float]]],
    k: int = 30,
) -> list[tuple[KnowledgeUnit, float]]:
    if not corpus:
        return []
    query = np.asarray(query_vector, dtype=np.float32)
    query /= np.linalg.norm(query) or 1.0
    matrix = np.asarray([vector for _, vector in corpus], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    scores = (matrix / norms) @ query
    order = np.argsort(-scores)[:k]
    return [(corpus[int(i)][0], float(scores[int(i)])) for i in order]


def rrf(
    rankings: list[list[KnowledgeUnit]],
    k: int = 30,
    c: int = 60,
) -> list[tuple[KnowledgeUnit, float]]:
    scores: dict[str, float] = {}
    by_id: dict[str, KnowledgeUnit] = {}
    for ranking in rankings:
        for rank, unit in enumerate(ranking, start=1):
            by_id[unit.unit_id] = unit
            scores[unit.unit_id] = scores.get(unit.unit_id, 0.0) + 1.0 / (c + rank)
    ordered = sorted(scores, key=lambda unit_id: scores[unit_id], reverse=True)
    return [(by_id[unit_id], scores[unit_id]) for unit_id in ordered[:k]]

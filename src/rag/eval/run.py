"""Checkpointed demo evaluation for the two-part experiment design."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from rag.core.config import PROJECT_ROOT
from rag.core.schema import KnowledgeUnit
from rag.demo import _units
from rag.eval.metrics import (
    hit_at_k,
    is_relevant,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from rag.generate.answer import REFUSAL, answer_question, format_context
from rag.index.embed import index_id_for
from rag.index.store import IndexStore
from rag.models.base import ChatMessage
from rag.models.hub import ModelHub
from rag.retrieve.search import BM25, dense_search, rrf, split_corpus

Progress = Callable[[str], None]
CONFIGS = ("R1_bm25", "R2_dense", "R3_hybrid", "R4_hybrid_rerank")
GENERATORS = ("generators.small", "generators.medium", "generators.large")
KS = (1, 5, 10)
REFUSE_BELOW = 0.2


def load_questions(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class Checkpoints:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS done (key TEXT PRIMARY KEY, payload TEXT NOT NULL)"
        )
        self._conn.commit()

    def get(self, key: str) -> dict | None:
        row = self._conn.execute("SELECT payload FROM done WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, payload: dict) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO done (key, payload) VALUES (?, ?)",
            (key, json.dumps(payload, ensure_ascii=False)),
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


async def retrieve_all(
    store: IndexStore,
    hub: ModelHub,
    questions: list[dict],
    courses: list[str],
    checkpoints: Checkpoints,
    progress: Progress,
) -> dict[str, dict[str, list[str]]]:
    units = _units(store, courses)
    bm25 = BM25(units)
    index_id = index_id_for(hub.spec("embedding"))
    corpus = store.vectors_for(index_id, courses)
    by_id = {unit.unit_id: unit for unit, _ in corpus}
    retrieved: dict[str, dict[str, list[str]]] = {}
    total = len(questions)
    for index, question in enumerate(questions, start=1):
        progress(f"[truy vấn {index}/{total}] {question['id']}: {question['question']}")
        cached = checkpoints.get(f"retrieve:{question['id']}")
        if cached:
            retrieved[question["id"]] = cached
            progress(f"[truy vấn {index}/{total}] dùng checkpoint")
            continue
        bm25_hits = [unit for unit, _ in bm25.search(question["question"], k=30)]
        [vector] = await hub.embedder().aembed_queries([question["question"]])
        text_corpus, visual_corpus = split_corpus(corpus)
        dense_hits = [unit for unit, _ in dense_search(vector, text_corpus, k=30)]
        visual_hits = [unit for unit, _ in dense_search(vector, visual_corpus, k=30)]
        hybrid = [unit for unit, _ in rrf([bm25_hits, dense_hits, visual_hits], k=30)]
        ranked = await hub.reranker().arerank(
            question["question"], [unit.text for unit in hybrid[:20]]
        )
        reranked = [hybrid[hit.index] for hit in ranked]
        scores = {hybrid[hit.index].unit_id: hit.score for hit in ranked}
        payload = {
            "R1_bm25": [unit.unit_id for unit in bm25_hits[:10]],
            "R2_dense": [unit.unit_id for unit in dense_hits[:10]],
            "R3_hybrid": [unit.unit_id for unit in hybrid[:10]],
            "R4_hybrid_rerank": [unit.unit_id for unit in reranked[:10]],
            "rerank_scores": scores,
        }
        checkpoints.put(f"retrieve:{question['id']}", payload)
        retrieved[question["id"]] = payload
        top = reranked[0].text[:70].replace("\n", " ") if reranked else ""
        progress(f"[truy vấn {index}/{total}] xong, top rerank: {top}")
    retrieved["_by_id"] = {unit_id: unit.model_dump() for unit_id, unit in by_id.items()}  # type: ignore[assignment]
    return retrieved


def score_retrieval(questions: list[dict], retrieved: dict) -> list[dict]:
    rows = []
    by_id = {
        unit_id: KnowledgeUnit.model_validate(payload)
        for unit_id, payload in retrieved["_by_id"].items()
    }
    corpus = list(by_id.values())
    for config in CONFIGS:
        scoped = [item for item in questions if not item["off_topic"]]
        for k in KS:
            hits, mrrs, precisions, recalls, ndcgs = [], [], [], [], []
            gold_hits = []
            for question in scoped:
                units = [
                    by_id[unit_id]
                    for unit_id in retrieved[question["id"]][config]
                    if unit_id in by_id
                ]
                phrases = question.get("gold_phrases") or []
                gold_ids = question.get("gold_unit_ids") or []
                relevant_total = sum(is_relevant(unit, phrases, gold_ids) for unit in corpus)
                hits.append(hit_at_k(units, phrases, k, gold_ids))
                precisions.append(precision_at_k(units, phrases, k, gold_ids))
                recalls.append(recall_at_k(units, phrases, k, relevant_total, gold_ids))
                ndcgs.append(ndcg_at_k(units, phrases, k, relevant_total, gold_ids))
                if gold_ids:
                    gold_set = set(gold_ids)
                    gold_hits.append(
                        1.0 if any(unit.unit_id in gold_set for unit in units[:k]) else 0.0
                    )
                if k == 10:
                    mrrs.append(reciprocal_rank(units[:10], phrases, gold_ids))
            rows.append(
                {
                    "config": config,
                    "k": k,
                    "hit": sum(hits) / len(hits),
                    "precision": sum(precisions) / len(precisions),
                    "recall": sum(recalls) / len(recalls),
                    "ndcg": sum(ndcgs) / len(ndcgs),
                    "gold_hit": (sum(gold_hits) / len(gold_hits)) if gold_hits else None,
                    "mrr": (sum(mrrs) / len(mrrs)) if mrrs else None,
                    "n": len(scoped),
                }
            )
    return rows


def score_retrieval_groups(questions: list[dict], retrieved: dict) -> list[dict]:
    by_id = {
        unit_id: KnowledgeUnit.model_validate(payload)
        for unit_id, payload in retrieved["_by_id"].items()
    }
    rows = []
    groups = sorted({item["group"] for item in questions if not item["off_topic"]})
    for config in CONFIGS:
        for group in groups:
            scoped = [
                item for item in questions if not item["off_topic"] and item["group"] == group
            ]
            hits = []
            for question in scoped:
                units = [
                    by_id[unit_id]
                    for unit_id in retrieved[question["id"]][config]
                    if unit_id in by_id
                ]
                hits.append(
                    hit_at_k(
                        units,
                        question.get("gold_phrases") or [],
                        10,
                        question.get("gold_unit_ids") or [],
                    )
                )
            rows.append(
                {
                    "config": config,
                    "group": group,
                    "hit": sum(hits) / len(hits) if hits else 0.0,
                    "hits": int(sum(hits)),
                    "n": len(scoped),
                }
            )
    return rows


async def generate_grid(
    hub: ModelHub,
    questions: list[dict],
    retrieved: dict,
    checkpoints: Checkpoints,
    progress: Progress,
    generator: str,
) -> None:
    by_id = {
        unit_id: KnowledgeUnit.model_validate(payload)
        for unit_id, payload in retrieved["_by_id"].items()
    }
    total = len(questions) * len(CONFIGS)
    done = 0
    for question in questions:
        for config in CONFIGS:
            done += 1
            key = f"answer:{generator}:{config}:{question['id']}"
            if checkpoints.get(key):
                progress(f"[{generator} {done}/{total}] bỏ qua {question['id']} {config}")
                continue
            progress(f"[{generator} {done}/{total}] sinh {question['id']} {config}")
            unit_ids = retrieved[question["id"]][config][:8]
            units = [by_id[unit_id] for unit_id in unit_ids if unit_id in by_id]
            scores = retrieved[question["id"]].get("rerank_scores") or {}
            best = max((scores.get(unit_id, 1.0) for unit_id in unit_ids), default=0.0)
            if config == "R4_hybrid_rerank" and best < REFUSE_BELOW:
                answer = REFUSAL
            else:
                answer = await answer_question_with(hub, generator, question["question"], units)
            checkpoints.put(key, {"answer": answer, "unit_ids": unit_ids})
            progress(f"[{generator} {done}/{total}] {answer[:90]}")


async def answer_question_with(
    hub: ModelHub, generator: str, question: str, units: list[KnowledgeUnit]
) -> str:
    original = hub.chat

    def selected(role: str):
        return original(generator if role == "generator" else role)

    hub.chat = selected  # type: ignore[method-assign]
    try:
        return await answer_question(hub, question, units)
    finally:
        hub.chat = original  # type: ignore[method-assign]


async def judge_grid(
    hub: ModelHub,
    questions: list[dict],
    checkpoints: Checkpoints,
    progress: Progress,
    retrieved: dict,
) -> list[dict]:
    by_id = {
        unit_id: KnowledgeUnit.model_validate(payload)
        for unit_id, payload in retrieved["_by_id"].items()
    }
    rows = []
    total = len(GENERATORS) * len(CONFIGS) * len(questions)
    done = 0
    for generator in GENERATORS:
        for config in CONFIGS:
            passed = 0
            refused_ok = 0
            off_topic = 0
            false_refuse = 0
            refusal_correct_count = 0
            in_scope = 0
            scores = {
                name: []
                for name in (
                    "correctness",
                    "faithfulness",
                    "completeness",
                    "practicality",
                    "citation_precision",
                )
            }
            for question in questions:
                done += 1
                key = f"judge-context:{generator}:{config}:{question['id']}"
                cached = checkpoints.get(key)
                if cached is None:
                    answer = checkpoints.get(f"answer:{generator}:{config}:{question['id']}")
                    unit_ids = (answer or {}).get("unit_ids")
                    if unit_ids is None:
                        unit_ids = retrieved[question["id"]][config][:8]
                    units = [by_id[unit_id] for unit_id in unit_ids if unit_id in by_id]
                    progress(f"[judge {done}/{total}] {generator} {config} {question['id']}")
                    cached = await _judge_one(
                        hub,
                        question,
                        answer["answer"] if answer else "",
                        format_context(units),
                    )
                    checkpoints.put(key, cached)
                refused = bool(cached["refused"])
                refusal_correct = refusal_is_correct(refused, bool(question["off_topic"]))
                cached["refusal_correct"] = refusal_correct
                refusal_correct_count += int(refusal_correct)
                if question["off_topic"]:
                    off_topic += 1
                    refused_ok += int(refused)
                else:
                    in_scope += 1
                    false_refuse += int(refused)
                    passed += int(cached["verdict"] == "pass")
                    for name, values in scores.items():
                        value = cached.get(name)
                        if isinstance(value, (int, float)):
                            values.append(float(value))
            row = {
                "generator": generator,
                "config": config,
                "pass_rate": passed / in_scope if in_scope else 0.0,
                "false_refusal": false_refuse / in_scope if in_scope else 0.0,
                "refusal_accuracy": refused_ok / off_topic if off_topic else 0.0,
                "refusal_correct_rate": (
                    refusal_correct_count / len(questions) if questions else 0.0
                ),
                "n_in_scope": in_scope,
                "n_off_topic": off_topic,
            }
            for name, values in scores.items():
                row[name] = sum(values) / len(values) if values else None
            rows.append(row)
    return rows


def refusal_is_correct(refused: bool, off_topic: bool) -> bool:
    """Câu ngoài phạm vi phải từ chối; câu trong phạm vi không được từ chối nhầm."""
    return refused if off_topic else not refused


def is_refusal(answer: str) -> bool:
    text = " ".join(answer.lower().split())
    if answer.strip() == REFUSAL:
        return True
    return "không tìm thấy thông tin" in text and "học liệu" in text


async def _judge_one(hub: ModelHub, question: dict, answer: str, context: str) -> dict:
    refused = is_refusal(answer)
    prompt = (
        "Chấm câu trả lời của trợ lý học tập. Chỉ trả về JSON với các khóa "
        "correctness (1-5), faithfulness (1-5), completeness (1-5), practicality (1-5), "
        "citation_precision (0-1), refused (true/false), refusal_correct (true/false), "
        "verdict (pass hoặc fail), rationale.\n"
        "refusal_correct: true khi câu ngoài phạm vi được từ chối, "
        "hoặc câu trong phạm vi không bị từ chối.\n"
        "correctness: đúng đắn so với đáp án tham chiếu và bằng chứng trong ngữ cảnh.\n"
        "faithfulness: câu trả lời không khẳng định điều gì ngoài ngữ cảnh đã truy xuất.\n"
        "citation_precision: tỷ lệ trích dẫn [n] mà nguồn [n] "
        "trong ngữ cảnh thực sự hỗ trợ nhận định.\n"
        f"Câu hỏi: {question['question']}\n"
        f"Đáp án tham chiếu: {question['answer']}\n"
        f"Ngữ cảnh đã truy xuất:\n{context or '(không có ngữ cảnh)'}\n\n"
        f"Câu trả lời: {answer}\n"
        f"Câu ngoài phạm vi: {question['off_topic']}"
    )
    try:
        result = await hub.chat("judge").agenerate([ChatMessage("user", prompt)])
        parsed = _parse_json(result.text)
    except Exception:
        parsed = {}
    verdict = parsed.get("verdict")
    if verdict not in {"pass", "fail"}:
        if question["off_topic"]:
            verdict = "pass" if refused else "fail"
        else:
            verdict = "pass" if (not refused and parsed.get("correctness", 0) >= 3) else "fail"
            if not parsed and not refused and question["gold_phrases"]:
                verdict = (
                    "pass"
                    if any(phrase.lower() in answer.lower() for phrase in question["gold_phrases"])
                    else "fail"
                )
    refused = refused or bool(parsed.get("refused"))
    return {
        "refused": refused,
        "refusal_correct": refusal_is_correct(refused, bool(question["off_topic"])),
        "verdict": verdict,
        "correctness": parsed.get("correctness"),
        "faithfulness": parsed.get("faithfulness"),
        "completeness": parsed.get("completeness"),
        "practicality": parsed.get("practicality"),
        "citation_precision": parsed.get("citation_precision"),
        "raw": parsed,
    }


def _parse_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}


def _fmt(value) -> str:
    return "" if value is None else f"{value:.3f}"


def write_report(
    run_dir: Path,
    retrieval: list[dict],
    answers: list[dict],
    meta: dict,
    groups: list[dict] | None = None,
) -> Path:
    lines = [
        "# Kết quả đánh giá demo",
        "",
        f"- Môn: {', '.join(meta['courses'])}",
        f"- Model: {meta['models']}",
        f"- Bộ câu hỏi: {meta.get('questions', 'eval/data/demo_qa.jsonl')}",
        (
            f"- Câu hỏi: {meta['n_questions']} "
            f"({meta['n_in_scope']} trong phạm vi, {meta['n_off_topic']} ngoài phạm vi)"
        ),
        "- Bản chạy thử trên 2 môn bằng model cục bộ, chưa phải lưới 1.100 câu của Option A.",
        "",
        "## Phần 1: truy vấn",
        "",
        (
            "| Cấu hình | K | Precision@K | Hit@K | nDCG@K | Recall@K | "
            "Hit@K theo gold_unit_ids | MRR@10 |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in retrieval:
        lines.append(
            f"| {row['config']} | {row['k']} | {_fmt(row.get('precision'))} | "
            f"{row['hit']:.3f} | {_fmt(row.get('ndcg'))} | {_fmt(row.get('recall'))} | "
            f"{_fmt(row.get('gold_hit'))} | {_fmt(row['mrr'])} |"
        )
    if groups:
        names = sorted({row["group"] for row in groups})
        lines += [
            "",
            "### Hit@10 theo nhóm câu hỏi",
            "",
            "| Cấu hình | " + " | ".join(names) + " |",
            "|---|" + "---:|" * len(names),
        ]
        for config in CONFIGS:
            cells = []
            for name in names:
                row = next(
                    item for item in groups if item["config"] == config and item["group"] == name
                )
                cells.append(f"{row['hits']}/{row['n']}")
            lines.append(f"| {config} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Phần 2: câu trả lời, mọi cấu hình × mọi model sinh",
        "",
        (
            "| Model sinh | Cấu hình | Tỷ lệ đạt | Đúng đắn | Trung thực | Đầy đủ | "
            "Thực tiễn | Trích dẫn | Từ chối nhầm | Từ chối đúng câu ngoài phạm vi | "
            "Tỷ lệ refusal_correct |"
        ),
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in answers:
        lines.append(
            f"| {row['generator']} | {row['config']} | {row['pass_rate']:.3f} | "
            f"{_fmt(row.get('correctness'))} | {_fmt(row.get('faithfulness'))} | "
            f"{_fmt(row.get('completeness'))} | {_fmt(row.get('practicality'))} | "
            f"{_fmt(row.get('citation_precision'))} | "
            f"{row['false_refusal']:.3f} | {row['refusal_accuracy']:.3f} | "
            f"{_fmt(row.get('refusal_correct_rate'))} |"
        )
    path = run_dir / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (run_dir / "retrieval.json").write_text(
        json.dumps(retrieval, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (run_dir / "answers.json").write_text(
        json.dumps(answers, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if groups is not None:
        (run_dir / "retrieval_groups.json").write_text(
            json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return path


def new_run_dir() -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = PROJECT_ROOT / "eval" / "runs" / stamp
    path.mkdir(parents=True, exist_ok=True)
    return path

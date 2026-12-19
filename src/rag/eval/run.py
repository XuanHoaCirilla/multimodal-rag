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
from rag.eval.metrics import hit_at_k, reciprocal_rank
from rag.generate.answer import REFUSAL, answer_question
from rag.index.embed import index_id_for
from rag.index.store import IndexStore
from rag.models.base import ChatMessage
from rag.models.hub import ModelHub
from rag.retrieve.search import BM25, dense_search, rrf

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
        dense_hits = [unit for unit, _ in dense_search(vector, corpus, k=30)]
        hybrid = [unit for unit, _ in rrf([bm25_hits, dense_hits], k=30)]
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
    for config in CONFIGS:
        scoped = [item for item in questions if not item["off_topic"]]
        for k in KS:
            hits = []
            mrrs = []
            for question in scoped:
                units = [
                    by_id[unit_id]
                    for unit_id in retrieved[question["id"]][config]
                    if unit_id in by_id
                ]
                hits.append(hit_at_k(units, question["gold_phrases"], k))
                if k == 10:
                    mrrs.append(reciprocal_rank(units, question["gold_phrases"]))
            rows.append(
                {
                    "config": config,
                    "k": k,
                    "hit": sum(hits) / len(hits),
                    "mrr": (sum(mrrs) / len(mrrs)) if mrrs else None,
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
) -> list[dict]:
    rows = []
    total = len(GENERATORS) * len(CONFIGS) * len(questions)
    done = 0
    for generator in GENERATORS:
        for config in CONFIGS:
            passed = 0
            refused_ok = 0
            off_topic = 0
            false_refuse = 0
            in_scope = 0
            for question in questions:
                done += 1
                key = f"judge:{generator}:{config}:{question['id']}"
                cached = checkpoints.get(key)
                if cached is None:
                    answer = checkpoints.get(f"answer:{generator}:{config}:{question['id']}")
                    progress(f"[judge {done}/{total}] {generator} {config} {question['id']}")
                    cached = await _judge_one(hub, question, answer["answer"] if answer else "")
                    checkpoints.put(key, cached)
                refused = bool(cached["refused"])
                if question["off_topic"]:
                    off_topic += 1
                    refused_ok += int(refused)
                else:
                    in_scope += 1
                    false_refuse += int(refused)
                    passed += int(cached["verdict"] == "pass")
            rows.append(
                {
                    "generator": generator,
                    "config": config,
                    "pass_rate": passed / in_scope if in_scope else 0.0,
                    "false_refusal": false_refuse / in_scope if in_scope else 0.0,
                    "refusal_accuracy": refused_ok / off_topic if off_topic else 0.0,
                    "n_in_scope": in_scope,
                    "n_off_topic": off_topic,
                }
            )
    return rows


async def _judge_one(hub: ModelHub, question: dict, answer: str) -> dict:
    refused = answer.strip() == REFUSAL
    prompt = (
        "Chấm câu trả lời của trợ lý học tập. Chỉ trả về JSON với các khóa "
        "correctness (1-5), refused (true/false), verdict (pass hoặc fail).\n"
        f"Câu hỏi: {question['question']}\n"
        f"Đáp án tham chiếu: {question['answer']}\n"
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
    return {
        "refused": refused or bool(parsed.get("refused")),
        "verdict": verdict,
        "correctness": parsed.get("correctness"),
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


def write_report(run_dir: Path, retrieval: list[dict], answers: list[dict], meta: dict) -> Path:
    lines = [
        "# Kết quả đánh giá demo",
        "",
        f"- Môn: {', '.join(meta['courses'])}",
        f"- Model: {meta['models']}",
        (
            f"- Câu hỏi: {meta['n_questions']} "
            f"({meta['n_in_scope']} trong phạm vi, {meta['n_off_topic']} ngoài phạm vi)"
        ),
        "- Bản chạy thử trên 2 môn bằng model cục bộ, chưa phải lưới 1.100 câu của Option A.",
        "",
        "## Phần 1: truy vấn",
        "",
        "| Cấu hình | K | Hit@K | MRR@10 |",
        "|---|---:|---:|---:|",
    ]
    for row in retrieval:
        mrr = "" if row["mrr"] is None else f"{row['mrr']:.3f}"
        lines.append(f"| {row['config']} | {row['k']} | {row['hit']:.3f} | {mrr} |")
    lines += [
        "",
        "## Phần 2: câu trả lời, mọi cấu hình × mọi model sinh",
        "",
        "| Model sinh | Cấu hình | Tỷ lệ đạt | Từ chối nhầm | Từ chối đúng câu ngoài phạm vi |",
        "|---|---|---:|---:|---:|",
    ]
    for row in answers:
        lines.append(
            f"| {row['generator']} | {row['config']} | {row['pass_rate']:.3f} | "
            f"{row['false_refusal']:.3f} | {row['refusal_accuracy']:.3f} |"
        )
    path = run_dir / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (run_dir / "retrieval.json").write_text(
        json.dumps(retrieval, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (run_dir / "answers.json").write_text(
        json.dumps(answers, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path


def new_run_dir() -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = PROJECT_ROOT / "eval" / "runs" / stamp
    path.mkdir(parents=True, exist_ok=True)
    return path

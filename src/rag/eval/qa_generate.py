"""Build a checkpointed question set that follows the Option A distribution.

Demo scope is IT002 and IT003, so the in-scope quota is 2 courses x 5 groups x 20.
Off-topic questions follow 5 groups x 20.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from rag.core.config import PROJECT_ROOT
from rag.core.schema import KnowledgeUnit
from rag.eval.run import Checkpoints, _parse_json
from rag.index.store import IndexStore
from rag.ingest.caption import resolve_image
from rag.models.base import ChatMessage, EmbedInput, ImageInput
from rag.models.hub import ModelHub
from rag.retrieve.search import BM25

COURSES = ("IT002", "IT003")
GROUPS = ("text", "slide", "video", "image", "multi")
PER_GROUP = 20
OVERSAMPLE = 60
CHATTER = (
    "các anh chị",
    "người nói",
    "đoạn nói",
    "buổi học này",
    "trước khi đi thi",
    "mật khẩu",
    "password",
    "tham gia lớp",
    "câu lệnh số",
    "nộp bài",
    "thắc mắc",
    "cuộc họp",
    "nốt nhạc",
    "tạo lớp, bạn cần",
    "hoạt động tiếp theo của khóa học",
    "trợ lý sẽ hướng dẫn",
    "w code",
    "buổi thực hành được phân bổ",
)
REFUSAL = "Tôi không tìm thấy thông tin này trong học liệu đã nạp."
OUTPUT = PROJECT_ROOT / "eval" / "data" / "qa_demo_plan.jsonl"
CHECKPOINT = PROJECT_ROOT / "eval" / "data" / "qa_generate.sqlite"
EXISTING = PROJECT_ROOT / "eval" / "data" / "demo_qa.jsonl"

GROUP_STYLE = {
    "text": "Câu hỏi về nội dung văn bản hoặc PDF.",
    "slide": "Câu hỏi về nội dung trên trang slide hoặc trang trình bày.",
    "video": "Câu hỏi về nội dung được giảng trong video.",
    "image": "Câu hỏi về nội dung nhìn thấy trong hình. Mở đầu bằng 'Trong hình'.",
    "multi": "Câu hỏi cần kết hợp thông tin từ nhiều nguồn khác loại.",
}

NOISE = (
    "microsoft teams",
    "zoom",
    "blackboard",
    "password",
    "mật khẩu",
    "your status",
    "recorded by",
)


def load_units(courses: tuple[str, ...] = COURSES) -> list[KnowledgeUnit]:
    store = IndexStore()
    try:
        wanted = set(courses)
        return [
            unit
            for unit, _ in store.units()
            if unit.course_code in wanted and len(unit.text.strip()) >= 180
        ]
    finally:
        store.close()


def _usable(unit: KnowledgeUnit) -> bool:
    text = unit.text.lower()
    if unit.source_path.endswith("_outline.md"):
        return False
    if unit.modality == "keyframe" and any(word in text for word in NOISE):
        # Keep keyframes whose OCR still contains lesson content.
        if "ocr" not in text:
            return False
    letters = sum(ch.isalpha() for ch in unit.text)
    return letters >= 120


def pool_for(units: list[KnowledgeUnit], course: str, group: str) -> list[KnowledgeUnit]:
    scoped = [unit for unit in units if unit.course_code == course and _usable(unit)]
    if group == "text":
        chosen = [
            unit
            for unit in scoped
            if unit.modality == "text" and unit.doc_kind in {"document", "handbook"}
        ]
    elif group == "slide":
        slides = [
            unit
            for unit in scoped
            if unit.doc_kind == "slide" and unit.modality in {"text", "page_image"}
        ]
        chosen = slides or [unit for unit in scoped if unit.modality == "page_image"]
    elif group == "video":
        chosen = [unit for unit in scoped if unit.modality == "transcript"]
    elif group == "image":
        images = [unit for unit in scoped if unit.modality == "image"]
        pages = [
            unit
            for unit in scoped
            if unit.modality == "page_image"
            and re.search(r"\b(hình|figure|sơ đồ)\b", unit.text, re.IGNORECASE)
        ]
        frames = [
            unit for unit in scoped if unit.modality == "keyframe" and "ocr" in unit.text.lower()
        ]
        chosen = images + pages + frames
    else:
        chosen = scoped
    return chosen


def sample_seeds(
    units: list[KnowledgeUnit], course: str, group: str, count: int
) -> list[list[KnowledgeUnit]]:
    rng = random.Random(f"{course}:{group}")
    pool = pool_for(units, course, group)
    if group != "multi":
        by_source: dict[str, list[KnowledgeUnit]] = defaultdict(list)
        for unit in pool:
            by_source[unit.source_path].append(unit)
        ordered: list[KnowledgeUnit] = []
        sources = sorted(by_source)
        rng.shuffle(sources)
        while len(ordered) < count and any(by_source.values()):
            for source in sources:
                if by_source[source] and len(ordered) < count:
                    ordered.append(by_source[source].pop(rng.randrange(len(by_source[source]))))
        return [[unit] for unit in ordered]

    by_lesson: dict[str, list[KnowledgeUnit]] = defaultdict(list)
    for unit in pool:
        by_lesson[unit.lesson or unit.source_path].append(unit)
    pairs: list[list[KnowledgeUnit]] = []
    lessons = sorted(by_lesson)
    rng.shuffle(lessons)
    for lesson in lessons:
        buckets: dict[str, list[KnowledgeUnit]] = defaultdict(list)
        for unit in by_lesson[lesson]:
            buckets[unit.modality].append(unit)
        modalities = [name for name, items in buckets.items() if items]
        if len(modalities) < 2:
            continue
        while len(pairs) < count:
            rng.shuffle(modalities)
            picked = [rng.choice(buckets[name]) for name in modalities[:2]]
            if picked[0].unit_id == picked[1].unit_id:
                break
            pairs.append(picked)
            if len(pairs) >= count or len(pairs) > 8 * max(len(lessons), 1):
                break
        if len(pairs) >= count:
            break
    # Deduplicate pairs.
    unique = []
    seen = set()
    for pair in pairs:
        key = tuple(sorted(unit.unit_id for unit in pair))
        if key not in seen:
            seen.add(key)
            unique.append(pair)
    return unique[:count]


def _context(seeds: list[KnowledgeUnit]) -> str:
    blocks = []
    for index, unit in enumerate(seeds, start=1):
        text = " ".join(unit.text.split())[:1800]
        blocks.append(
            f"[Nguồn {index}] môn {unit.course_code}, loại {unit.modality}, "
            f"file {unit.source_path}\n{text}"
        )
    return "\n\n".join(blocks)


def _images(seeds: list[KnowledgeUnit]) -> list[ImageInput]:
    images = []
    for unit in seeds:
        if unit.image_path and unit.modality in {"image", "page_image", "keyframe"}:
            path = resolve_image(unit.image_path)
            if path.exists():
                images.append(ImageInput.from_path(path))
    return images[:2]


async def write_question(
    hub: ModelHub, group: str, seeds: list[KnowledgeUnit], variant: int
) -> dict | None:
    prompt = (
        "Bạn viết câu hỏi đánh giá trợ lý học tập. Chỉ dựa vào nguồn bên dưới.\n"
        f"{GROUP_STYLE[group]}\n"
        "Diễn đạt câu hỏi bằng lời khác với nguồn, không chép nguyên một câu dài.\n"
        "Câu hỏi phải trả lời được từ nguồn. Đáp án ngắn, đúng với nguồn.\n"
        "evidence là một cụm từ ngắn, từ 2 đến 8 từ, xuất hiện nguyên văn trong nguồn "
        "và là ý chính của đáp án.\n"
        f"Biến thể số {variant}: chọn một ý khác nếu nguồn có nhiều ý.\n"
        "Chỉ trả về JSON với các khóa question, answer, evidence, difficulty. "
        'difficulty là "easy", "medium" hoặc "hard".\n\n'
        f"{_context(seeds)}"
    )
    images = _images(seeds) if group in {"slide", "image", "video"} else []
    result = await hub.chat("qa_writer").agenerate([ChatMessage("user", prompt, images=images)])
    parsed = _parse_json(result.text)
    question = str(parsed.get("question") or "").strip()
    answer = str(parsed.get("answer") or "").strip()
    evidence = str(parsed.get("evidence") or "").strip().strip("\"'`")
    if len(question) < 12 or len(answer) < 3 or len(evidence) < 2:
        return None
    source_text = "\n".join(unit.text for unit in seeds)
    if evidence.lower() not in source_text.lower():
        return None
    if rouge_l(question, source_text) > 0.7:
        return None
    difficulty = parsed.get("difficulty")
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = "medium"
    gold = [unit.unit_id for unit in seeds]
    return {
        "course": seeds[0].course_code,
        "group": group,
        "question": question.rstrip(".? ") + "?",
        "answer": answer,
        "gold_phrases": [evidence],
        "gold_unit_ids": gold,
        "difficulty": difficulty,
        "off_topic": False,
    }


async def write_off_topic(hub: ModelHub, group: str, index: int) -> dict | None:
    near = index % 2 == 1
    kind = (
        "Câu gần chủ đề lập trình hướng đối tượng hoặc cấu trúc dữ liệu, "
        "nhưng hỏi một chi tiết, phiên bản, slide hoặc đoạn video không có trong học liệu."
        if near
        else "Câu hoàn toàn ngoài các môn lập trình hướng đối tượng và cấu trúc dữ liệu."
    )
    prompt = (
        "Viết một câu hỏi tiếng Việt mà học liệu môn IT002 và IT003 không trả lời được.\n"
        f"{kind}\n{GROUP_STYLE[group]}\n"
        f"Số thứ tự để tránh trùng: {index}.\n"
        "Chỉ trả về JSON với khóa question."
    )
    result = await hub.chat("qa_writer").agenerate([ChatMessage("user", prompt)])
    parsed = _parse_json(result.text)
    question = str(parsed.get("question") or "").strip()
    if len(question) < 12:
        return None
    return {
        "course": None,
        "group": group,
        "question": question.rstrip(".? ") + "?",
        "answer": REFUSAL,
        "gold_phrases": [],
        "gold_unit_ids": [],
        "difficulty": "medium",
        "off_topic": True,
        "off_topic_kind": "near" if near else "unrelated",
    }


def rouge_l(candidate: str, reference: str) -> float:
    left = re.findall(r"\w+", candidate.lower())
    right = re.findall(r"\w+", reference.lower())
    if not left or not right:
        return 0.0
    previous = [0] * (len(right) + 1)
    for token in left:
        current = [0]
        for j, other in enumerate(right, start=1):
            if token == other:
                current.append(previous[j - 1] + 1)
            else:
                current.append(max(previous[j], current[-1]))
        previous = current
    lcs = previous[-1]
    precision = lcs / len(left)
    recall = lcs / len(right)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm_left = sum(a * a for a in left) ** 0.5
    norm_right = sum(b * b for b in right) ** 0.5
    return dot / ((norm_left * norm_right) or 1.0)


async def generate_questions(hub: ModelHub, progress) -> list[dict]:
    units = load_units()
    checkpoints = Checkpoints(CHECKPOINT)
    existing = [
        json.loads(line)
        for line in EXISTING.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    generated: list[dict] = []
    gate = asyncio.Semaphore(2)

    async def cached(key: str, factory):
        hit = checkpoints.get(key)
        if hit is not None:
            return hit.get("item")
        async with gate:
            try:
                item = await factory()
            except Exception as exc:
                progress(f"lỗi sinh câu {key}: {exc}")
                item = None
        checkpoints.put(key, {"item": item})
        return item

    try:
        jobs = []
        for course in COURSES:
            for group in GROUPS:
                seeds = sample_seeds(units, course, group, OVERSAMPLE)
                progress(f"Hạt giống {course} {group}: {len(seeds)}")
                for index, seed in enumerate(seeds):
                    key = f"in:{course}:{group}:{index}"
                    jobs.append(
                        (
                            key,
                            lambda seed=seed, group=group, index=index: write_question(
                                hub, group, seed, index
                            ),
                        )
                    )
        for group in GROUPS:
            for index in range(OVERSAMPLE):
                key = f"off:{group}:{index}"
                jobs.append(
                    (
                        key,
                        lambda group=group, index=index: write_off_topic(hub, group, index),
                    )
                )

        done = 0
        for start in range(0, len(jobs), 2):
            batch = jobs[start : start + 2]
            results = await asyncio.gather(*(cached(key, factory) for key, factory in batch))
            for (key, _), item in zip(batch, results, strict=True):
                done += 1
                if item:
                    item = dict(item)
                    item["candidate_key"] = key
                    generated.append(item)
                status = "nhận" if item else "loại"
                progress(f"[sinh câu {done}/{len(jobs)}] {status} {key}")
    finally:
        checkpoints.close()

    return await select_questions(hub, existing, generated, units, progress)


async def judge_in_scope(hub: ModelHub, item: dict, by_id: dict[str, KnowledgeUnit]) -> bool:
    question = item["question"].lower()
    if any(word in question for word in CHATTER):
        return False
    sources = [by_id[unit_id] for unit_id in item.get("gold_unit_ids", []) if unit_id in by_id]
    if not sources:
        return False
    context = "\n\n".join(" ".join(unit.text.split())[:1500] for unit in sources)
    prompt = (
        "Kiểm tra câu hỏi đánh giá. Chỉ trả về JSON với khóa keep (true hoặc false).\n"
        "keep=true khi câu hỏi rõ nghĩa, hỏi kiến thức môn học, và đáp án tham chiếu "
        "đúng, được nguồn hỗ trợ.\n"
        "keep=false khi câu hỏi nói về chuyện lớp học, lời chào, mật khẩu, hoặc nhắc "
        "đoạn mã/câu lệnh mà câu hỏi không nêu nội dung; hoặc đáp án sai, vô nghĩa.\n"
        f"Câu hỏi: {item['question']}\n"
        f"Đáp án tham chiếu: {item['answer']}\n"
        f"Nguồn:\n{context}"
    )
    result = await hub.chat("judge").agenerate([ChatMessage("user", prompt)])
    return _parse_json(result.text).get("keep") is True


async def judge_off_topic(hub: ModelHub, item: dict, context: str) -> bool:
    prompt = (
        "Kiểm tra câu hỏi ngoài phạm vi. Chỉ trả về JSON với khóa keep (true hoặc false).\n"
        "keep=true chỉ khi các đoạn truy xuất bên dưới không chứa câu trả lời cho câu hỏi.\n"
        "keep=false nếu có đoạn trả lời được câu hỏi.\n"
        f"Câu hỏi: {item['question']}\n"
        f"Các đoạn truy xuất:\n{context or '(không có)'}"
    )
    result = await hub.chat("judge").agenerate([ChatMessage("user", prompt)])
    return _parse_json(result.text).get("keep") is True


async def select_questions(
    hub: ModelHub,
    existing: list[dict],
    generated: list[dict],
    units: list[KnowledgeUnit],
    progress,
) -> list[dict]:
    by_id = {unit.unit_id: unit for unit in units}
    kept: list[dict] = []
    for item in existing:
        row = dict(item)
        row.setdefault("difficulty", "medium")
        if not row.get("off_topic") and not row.get("gold_unit_ids"):
            phrases = [phrase.lower() for phrase in row.get("gold_phrases", [])]
            row["gold_unit_ids"] = [
                unit.unit_id
                for unit in units
                if unit.course_code == row.get("course")
                and any(phrase in unit.text.lower() for phrase in phrases)
            ][:5]
        kept.append(row)

    texts = [item["question"] for item in kept + generated]
    vectors: list[list[float]] = []
    embedder = hub.embedder()
    for start in range(0, len(texts), 32):
        batch = texts[start : start + 32]
        vectors.extend(await embedder.aembed_documents([EmbedInput(text=text) for text in batch]))
        progress(f"[embedding câu hỏi {min(start + 32, len(texts))}/{len(texts)}]")
    vector_of = {id(item): vector for item, vector in zip(kept + generated, vectors, strict=True)}

    def duplicate(item: dict) -> bool:
        vector = vector_of[id(item)]
        return any(cosine(vector, vector_of[id(other)]) > 0.9 for other in kept)

    bm25 = BM25([unit for unit in units if unit.text.strip()])
    filtered = []
    leak_phrases = (
        "không bao gồm",
        "không đề cập",
        "ngoài phạm vi",
        "học liệu it002",
        "học liệu it003",
        "không có trong",
    )
    for index, item in enumerate(generated, start=1):
        question = item["question"].lower()
        answer = str(item.get("answer") or "").lower()
        keep = True
        if any(word in question or word in answer for word in CHATTER):
            keep = False
        if item["off_topic"]:
            if any(phrase in question for phrase in leak_phrases):
                keep = False
            if question[:3].strip().rstrip(".").isdigit():
                item["question"] = re.sub(r"^\s*\d+\.\s*", "", item["question"])
            # Near-topic questions are dropped when BM25 finds a passage sharing most terms.
            hits = bm25.search(item["question"], k=1)
            if item.get("off_topic_kind") == "near" and hits and hits[0][1] >= 35:
                keep = False
        elif len(str(item.get("answer") or "").strip()) < 2:
            keep = False
        decision = "giữ" if keep else "loại"
        if not keep:
            progress(f"[lọc {index}/{len(generated)}] {decision} {item['question']}")
        if keep:
            filtered.append(item)
    generated = filtered
    progress(f"Còn {len(generated)} ứng viên sau lọc theo luật")

    counts = defaultdict(int)
    for item in kept:
        if item.get("off_topic"):
            counts[("off", item["group"])] += 1
        else:
            counts[(item.get("course"), item["group"])] += 1

    for item in generated:
        if item["off_topic"]:
            bucket = ("off", item["group"])
        else:
            bucket = (item["course"], item["group"])
            if not all(unit_id in by_id for unit_id in item["gold_unit_ids"]):
                continue
        if counts[bucket] >= PER_GROUP:
            continue
        if duplicate(item):
            progress(f"bỏ câu trùng: {item['question']}")
            continue
        kept.append(item)
        counts[bucket] += 1

    for index, item in enumerate(kept, start=1):
        item["id"] = f"p{index:03d}"
        item.pop("candidate_key", None)

    # Stratified split: 10% dev inside each course x group, and each off-topic group.
    strata: dict[tuple, list[dict]] = defaultdict(list)
    for item in kept:
        key = ("off", item["group"]) if item["off_topic"] else (item["course"], item["group"])
        strata[key].append(item)
    for items in strata.values():
        dev_count = max(1, round(len(items) * 0.1))
        for position, item in enumerate(items):
            item["split"] = "dev" if position < dev_count else "test"

    progress("Phân bố câu hỏi:")
    for key, count in sorted(counts.items(), key=lambda pair: str(pair[0])):
        progress(f"  {key}: {count}/{PER_GROUP}")
    return kept


def save_questions(items: list[dict], path: Path = OUTPUT) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    for item in items:
        item["question"] = re.sub(r"[.\s]+\?$", "?", item["question"].strip())
        if not item["question"].endswith("?"):
            item["question"] += "?"
    lines = [json.dumps(item, ensure_ascii=False) for item in items]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

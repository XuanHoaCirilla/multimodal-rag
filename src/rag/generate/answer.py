"""Generate a cited answer from reranked passages."""

from __future__ import annotations

import re

from rag.core.schema import KnowledgeUnit
from rag.models.base import ChatMessage
from rag.models.hub import ModelHub

REFUSAL = "Tôi không tìm thấy thông tin này trong học liệu đã nạp."
_CITE = re.compile(r"\[(\d+)\]")


def format_context(units: list[KnowledgeUnit]) -> str:
    blocks = []
    for index, unit in enumerate(units, start=1):
        where = unit.lesson or unit.source_path
        if unit.page:
            where += f", trang {unit.page}"
        if unit.t_start is not None:
            where += f", {unit.t_start:.0f}s–{unit.t_end:.0f}s"
        blocks.append(f"[{index}] ({unit.course_code}, {unit.modality}, {where})\n{unit.text}")
    return "\n\n".join(blocks)


def drop_unknown_citations(answer: str, n_sources: int) -> str:
    def keep(match: re.Match[str]) -> str:
        number = int(match.group(1))
        return match.group(0) if 1 <= number <= n_sources else ""

    return _CITE.sub(keep, answer)


async def answer_question(hub: ModelHub, question: str, units: list[KnowledgeUnit]) -> str:
    if not units:
        return REFUSAL
    prompt = (
        "Trả lời câu hỏi của sinh viên chỉ bằng ngữ cảnh bên dưới. "
        "Mỗi ý phải kèm trích dẫn dạng [n]. "
        f"Nếu ngữ cảnh không đủ, trả lời đúng câu: {REFUSAL}\n\n"
        f"Ngữ cảnh:\n{format_context(units)}\n\nCâu hỏi: {question}"
    )
    result = await hub.chat("generator").agenerate([ChatMessage("user", prompt)])
    return drop_unknown_citations(result.text.strip(), len(units))

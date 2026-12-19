"""Split page or note text into overlapping chunks without crossing a source boundary."""

from __future__ import annotations

# Roughly 500 Vietnamese tokens. Overlap keeps a definition that sits on a chunk edge.
CHUNK_CHARS = 1600
OVERLAP_CHARS = 250


def chunk_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= size:
        return [cleaned]
    if overlap >= size:
        raise ValueError("overlap phải nhỏ hơn kích thước chunk")

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + size)
        if end < len(cleaned):
            cut = cleaned.rfind(" ", start + size // 2, end)
            if cut > start:
                end = cut
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks

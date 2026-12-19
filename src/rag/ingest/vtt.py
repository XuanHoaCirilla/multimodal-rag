"""YouTube rolling captions: keep only the newly spoken words, then window them."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TAG = re.compile(r"<[^>]+>")
_CUE = re.compile(r"(?P<start>\d{2}:\d{2}:\d{2}\.\d{3})\s+-->\s+(?P<end>\d{2}:\d{2}:\d{2}\.\d{3})")
WINDOW_S = 75.0
OVERLAP_S = 15.0
MIN_WINDOW_S = 20.0


@dataclass(frozen=True)
class Caption:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TranscriptWindow:
    start: float
    end: float
    text: str


def parse_timestamp(value: str) -> float:
    hours, minutes, rest = value.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest)


def parse_vtt(content: str) -> list[Caption]:
    """Return captions whose cue contains a `<c>` line (the new words of a rolling caption)."""
    captions: list[Caption] = []
    start = end = None
    fresh: list[str] = []
    saw_c = False

    def flush() -> None:
        nonlocal start, end, fresh, saw_c
        if start is not None and saw_c:
            text = " ".join(fresh).strip()
            if text:
                if captions and captions[-1].text == text and abs(captions[-1].end - start) < 0.05:
                    captions[-1] = Caption(captions[-1].start, end or captions[-1].end, text)
                else:
                    captions.append(Caption(start, end or start, text))
        start = end = None
        fresh = []
        saw_c = False

    for raw in content.splitlines():
        line = raw.strip()
        match = _CUE.search(line)
        if match:
            flush()
            start = parse_timestamp(match.group("start"))
            end = parse_timestamp(match.group("end"))
            continue
        if start is None or not line or line == "WEBVTT" or line.startswith(("Kind:", "Language:")):
            continue
        if "<c>" in line or "</c>" in line:
            saw_c = True
            text = _TAG.sub("", line).strip()
            if text:
                fresh.append(text)
    flush()
    return captions


def window_captions(
    captions: list[Caption],
    window_s: float = WINDOW_S,
    overlap_s: float = OVERLAP_S,
) -> list[TranscriptWindow]:
    if not captions:
        return []
    windows: list[TranscriptWindow] = []
    index = 0
    while index < len(captions):
        start = captions[index].start
        end_limit = start + window_s
        chosen: list[Caption] = []
        cursor = index
        while cursor < len(captions) and captions[cursor].start < end_limit:
            chosen.append(captions[cursor])
            cursor += 1
        if not chosen:
            chosen = [captions[index]]
            cursor = index + 1
        text = " ".join(item.text for item in chosen).strip()
        end = chosen[-1].end
        if text and (end - start >= MIN_WINDOW_S or not windows):
            windows.append(TranscriptWindow(start, end, text))
        elif text and windows:
            previous = windows[-1]
            windows[-1] = TranscriptWindow(previous.start, end, f"{previous.text} {text}".strip())
        if cursor >= len(captions):
            break
        overlap_from = end - overlap_s
        next_index = cursor
        while next_index > index and captions[next_index - 1].start >= overlap_from:
            next_index -= 1
        index = next_index if next_index > index else cursor
    return windows


def windows_from_segments(segments: list[tuple[float, float, str]]) -> list[TranscriptWindow]:
    captions = [Caption(start, end, text) for start, end, text in segments if text.strip()]
    return window_captions(captions)

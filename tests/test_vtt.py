from rag.ingest.chunk import chunk_text
from rag.ingest.vtt import parse_vtt, window_captions

SAMPLE = """WEBVTT
Kind: captions
Language: vi

00:00:06.040 --> 00:00:08.190 align:start position:0%
 
Hồi<00:00:06.160><c> trước</c><00:00:06.319><c> thì</c>

00:00:08.190 --> 00:00:08.200 align:start position:0%
Hồi trước thì
 

00:00:08.200 --> 00:00:10.190 align:start position:0%
Hồi trước thì
chuỗi<00:00:08.519><c> rồi</c>
"""


def test_parse_vtt_keeps_only_new_caption_words():
    captions = parse_vtt(SAMPLE)
    assert [item.text for item in captions] == ["Hồi trước thì", "chuỗi rồi"]
    assert captions[0].start == 6.04


def test_window_captions_covers_the_span():
    captions = parse_vtt(SAMPLE)
    windows = window_captions(captions, window_s=75, overlap_s=15)
    assert len(windows) == 1
    assert "chuỗi rồi" in windows[0].text


def test_chunk_text_overlaps_and_keeps_short_pages():
    assert chunk_text("ngắn") == ["ngắn"]
    text = " ".join(f"từ{i}" for i in range(400))
    chunks = chunk_text(text, size=80, overlap=20)
    assert len(chunks) > 1
    assert chunks[0] != chunks[1]

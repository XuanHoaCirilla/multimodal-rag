from pathlib import Path

from rag.index.embed import embed_pending
from rag.index.store import IndexStore
from rag.ingest.run import ingest
from rag.models.hub import ModelHub


def _course(tmp_path: Path) -> Path:
    root = tmp_path / "data" / "rag-uit-cntt"
    lesson = root / "IT003--demo" / "khac" / "chuong-05"
    lesson.mkdir(parents=True)
    (lesson / "ngan-xep.md").write_text(
        "Ngăn xếp hoạt động theo nguyên tắc LIFO. " * 8,
        encoding="utf-8",
    )
    video = root / "IT003--demo" / "video" / "buoi-05"
    video.mkdir(parents=True)
    (video / "abc.vi.vtt").write_text(
        "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nNgăn<00:00:01.200><c> xếp</c> là LIFO.\n",
        encoding="utf-8",
    )
    return root


def test_ingest_skips_unchanged_files(tmp_path: Path):
    root = _course(tmp_path)
    store = IndexStore(tmp_path / "index.sqlite")
    first = ingest(store, data_root=root, asr=False)
    second = ingest(store, data_root=root, asr=False)
    assert first["processed"] == 2
    assert second["processed"] == 0
    assert second["skipped"] == 2
    assert store.counts()["units_with_text"] >= 2
    store.close()


async def test_embed_resumes_from_checkpoint(tmp_path: Path, models_file: Path):
    root = _course(tmp_path)
    store = IndexStore(tmp_path / "index.sqlite")
    ingest(store, data_root=root, asr=False)
    hub = ModelHub.from_config(models_file, cache=False)

    first = await embed_pending(store, hub, limit=1)
    assert first["saved_this_run"] == 1
    calls_after_first = hub.embedder().calls

    second = await embed_pending(store, hub)
    assert second["saved_this_run"] == second["units_with_text"] - 1
    assert hub.embedder().calls > calls_after_first

    third = await embed_pending(store, hub)
    assert third["saved_this_run"] == 0
    store.close()

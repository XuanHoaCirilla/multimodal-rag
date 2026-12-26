"""Command line entry point: `uv run rag ...`."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from rag import local
from rag.core.config import PROJECT_ROOT, load_models_config, resolve_models_file
from rag.core.progress import Progress
from rag.demo import ask
from rag.eval.qa_generate import generate_questions, save_questions
from rag.eval.run import (
    CONFIGS,
    GENERATORS,
    Checkpoints,
    generate_grid,
    judge_grid,
    load_questions,
    retrieve_all,
    score_retrieval,
    score_retrieval_groups,
    write_report,
)
from rag.index.embed import embed_pending, index_id_for
from rag.index.merge import merge_index
from rag.index.store import IndexStore
from rag.ingest.caption import caption_images
from rag.ingest.run import ingest
from rag.ingest.visual import ingest_visual
from rag.models.base import ChatMessage, run_sync
from rag.models.hub import ModelHub

app = typer.Typer(no_args_is_help=True, help="Trợ lý học tập RAG đa phương thức")
models_app = typer.Typer(no_args_is_help=True, help="Xem và kiểm tra model của từng role")
local_app = typer.Typer(no_args_is_help=True, help="Tải và chạy model offline để test")
index_app = typer.Typer(
    no_args_is_help=True, help="Ingest và embedding, chạy lại được từ checkpoint"
)
app.add_typer(models_app, name="models")
app.add_typer(local_app, name="local")
app.add_typer(index_app, name="index")
console = Console(soft_wrap=True)
LOCAL_MODELS = PROJECT_ROOT / "configs" / "models.local.yaml"
DEMO_COURSES = ["IT002", "IT003"]

ModelsFile = Annotated[
    Path | None,
    typer.Option(
        "--models", help="File cấu hình model (mặc định $RAG_MODELS_FILE hoặc configs/models.yaml)"
    ),
]
Overrides = Annotated[
    list[str] | None,
    typer.Option("--set", help="Ghi đè một giá trị, ví dụ roles.judge.model=gpt-6.2-sol"),
]


@models_app.command("show")
def show(models: ModelsFile = None, overrides: Overrides = None) -> None:
    """Liệt kê role -> provider -> model, không gọi API."""
    config = load_models_config(models, overrides)
    table = Table(title=str(resolve_models_file(models).name))
    for column in ("Role", "Capability", "Provider", "Kind", "Model", "API key"):
        table.add_column(column, overflow="fold")
    for name, spec in config.iter_roles():
        provider = config.providers[spec.provider]
        has_key = "có" if provider.api_key() else f"thiếu {provider.api_key_env}"
        table.add_row(name, spec.capability, spec.provider, provider.kind, spec.model, has_key)
    console.print(table)
    for alias, target in config.aliases.items():
        console.print(f"alias [bold]{alias}[/bold] -> {target}")


async def _ping(hub: ModelHub, role: str, audio: Path | None) -> str:
    spec = hub.spec(role)
    if spec.capability == "chat":
        result = await hub.chat(role).agenerate([ChatMessage("user", "Trả lời đúng một từ: OK")])
        return result.text.strip()[:60]
    if spec.capability == "embed":
        embedder = hub.embedder(role)
        [vector] = await embedder.aembed_queries(["Ngăn xếp hoạt động theo nguyên tắc nào?"])
        return f"vector {len(vector)} chiều"
    if spec.capability == "rerank":
        hits = await hub.reranker(role).arerank(
            "Ngăn xếp hoạt động theo nguyên tắc nào?",
            ["Hôm nay trời mưa.", "Ngăn xếp (stack) hoạt động theo nguyên tắc LIFO."],
        )
        return f"tài liệu đứng đầu: #{hits[0].index}, điểm {hits[0].score:.3f}"
    if audio is None:
        raise RuntimeError("bỏ qua: cần --audio để thử nhận dạng giọng nói")
    segments = await hub.transcriber(role).atranscribe(audio)
    return f"{len(segments)} đoạn"


@models_app.command("check")
def check(
    roles: Annotated[
        list[str] | None, typer.Argument(help="Role cần thử; bỏ trống = tất cả")
    ] = None,
    models: ModelsFile = None,
    overrides: Overrides = None,
    audio: Annotated[Path | None, typer.Option(help="File audio ngắn để thử ASR")] = None,
) -> None:
    """Gọi thử mỗi role một lần (không dùng cache) để xác nhận key, slug và tham số."""
    hub = ModelHub.from_config(models, overrides, cache=False)
    table = Table(title="Kiểm tra model")
    for column in ("Role", "Model", "Kết quả", "Thời gian"):
        table.add_column(column, overflow="fold")
    failed = 0
    for role in roles or hub.config.role_names():
        started = time.perf_counter()
        try:
            outcome = f"[green]OK[/green] {run_sync(_ping(hub, role, audio))}"
        except Exception as exc:  # report every role instead of stopping at the first error
            failed += 1
            outcome = f"[red]Lỗi[/red] {type(exc).__name__}: {str(exc)[:120]}"
        table.add_row(role, hub.spec(role).model, outcome, f"{time.perf_counter() - started:.1f}s")
    console.print(table)
    raise typer.Exit(code=1 if failed else 0)


ServerNames = Annotated[
    list[str] | None,
    typer.Argument(help="Tên server trong configs/local-models.yaml; trống = tất cả"),
]


@local_app.command("download")
def local_download() -> None:
    """Tải các file model trong configs/local-models.yaml vào models/ (dùng $HF_TOKEN nếu có)."""
    total = 0
    for path in local.download(local.load_manifest()):
        size = path.stat().st_size
        total += size
        console.print(
            f"[green]OK[/green] {path.relative_to(local.PROJECT_ROOT)} ({size / 1e9:.2f} GB)"
        )
    console.print(f"Tổng: {total / 1e9:.2f} GB")


@local_app.command("serve")
def local_serve(names: ServerNames = None) -> None:
    """Chạy llama-server cho từng model và chờ tới khi sẵn sàng."""
    problems = local.start(local.load_manifest(), names)
    for problem in problems:
        console.print(f"[red]Lỗi[/red] {problem}")
    local_status()
    raise typer.Exit(code=1 if problems else 0)


@local_app.command("stop")
def local_stop(names: ServerNames = None) -> None:
    """Dừng các llama-server đã chạy bằng `rag local serve`."""
    stopped = local.stop(local.load_manifest(), names)
    console.print(f"Đã dừng: {', '.join(stopped) or 'không có server nào đang chạy'}")


@local_app.command("status")
def local_status() -> None:
    """Trạng thái từng server cục bộ."""
    table = Table(title="Model cục bộ")
    for column in ("Server", "Model", "Địa chỉ", "PID", "Trạng thái"):
        table.add_column(column, overflow="fold")
    for server, pid, ok in local.status(local.load_manifest()):
        state = "[green]sẵn sàng[/green]" if ok else ("đang nạp" if pid else "[dim]tắt[/dim]")
        table.add_row(server.name, server.alias, server.url, str(pid or "-"), state)
    console.print(table)


CourseOpt = Annotated[
    list[str] | None,
    typer.Option("--course", help="Mã môn, lặp lại được. Ví dụ: --course IT002 --course IT003"),
]
ForceOpt = Annotated[bool, typer.Option("--force", help="Bỏ checkpoint và làm lại từ đầu")]


def _progress() -> Progress:
    return Progress(lambda message: console.print(message))


def _models_or_local(models: Path | None) -> Path | None:
    if models is not None:
        return models
    if (PROJECT_ROOT / ".env").exists():
        return None
    console.print("Chưa có .env, demo dùng configs/models.local.yaml")
    return LOCAL_MODELS


def _ensure_servers(models: Path | None, names: list[str], progress: Progress) -> None:
    config = load_models_config(models)
    urls = " ".join(
        filter(
            None,
            [
                config.providers[config.role("embedding").provider].openai_base_url,
                config.providers[config.role("reranker").provider].base_url,
                config.providers[config.role("generator").provider].openai_base_url,
                config.providers[config.role("captioner").provider].openai_base_url,
            ],
        )
    )
    if "127.0.0.1" not in urls and "localhost" not in urls:
        return
    manifest = local.load_manifest()
    for name in names:
        server = next(item for item in manifest.servers if item.name == name)
        if local.healthy(server):
            progress(f"Server {name} đã sẵn sàng")
            continue
        progress(f"Đang nạp server {name} ({server.alias})...")
        problems = local.start(manifest, [name])
        if problems:
            raise typer.BadParameter("; ".join(problems))
        progress(f"Server {name} sẵn sàng tại {server.url}")


def _ensure_local_embedder(models: Path | None) -> None:
    _ensure_servers(models, ["embed"], _progress())


@app.command("ingest")
@index_app.command("ingest")
def ingest_cmd(
    course: CourseOpt = None,
    force: ForceOpt = False,
    asr: Annotated[
        bool, typer.Option("--asr/--no-asr", help="Nhận dạng video thiếu phụ đề")
    ] = True,
    models: ModelsFile = None,
) -> None:
    """Đọc học liệu thành đơn vị tri thức. File đã xong được bỏ qua khi chạy lại."""
    progress = _progress()
    store = IndexStore()
    try:
        result = ingest(
            store,
            course=course,
            force=force,
            asr=asr,
            models=models,
            progress=progress,
        )
        counts = store.counts()
    finally:
        store.close()
    console.print(
        f"Ingest: xử lý {result['processed']}, bỏ qua {result['skipped']}, lỗi {result['failed']}. "
        f"Đơn vị: {counts['units']} (có chữ: {counts['units_with_text']})."
    )
    if result["failed"]:
        raise typer.Exit(code=1)


@app.command("embed")
@index_app.command("embed")
def embed_cmd(
    models: ModelsFile = None,
    overrides: Overrides = None,
    force: ForceOpt = False,
    limit: Annotated[int | None, typer.Option(help="Chỉ nhúng N đơn vị đầu, để thử")] = None,
    course: CourseOpt = None,
) -> None:
    """Nhúng các đơn vị chưa có vector. Chạy lại sẽ tiếp tục từ lô đã lưu."""
    progress = _progress()
    _ensure_local_embedder(models)
    hub = ModelHub.from_config(models, overrides)
    store = IndexStore()
    try:
        counts = run_sync(
            embed_pending(
                store,
                hub,
                force=force,
                limit=limit,
                courses=course,
                progress=progress,
            )
        )
    except KeyboardInterrupt:
        console.print("Đã lưu checkpoint. Chạy lại cùng lệnh để tiếp tục.")
        raise typer.Exit(code=130) from None
    except Exception as exc:
        console.print(f"[red]Dừng vì lỗi[/red] {type(exc).__name__}: {exc}")
        console.print(
            "Các lô đã xong vẫn nằm trong artifacts/index.sqlite. Chạy lại cùng lệnh để tiếp tục."
        )
        raise typer.Exit(code=1) from None
    finally:
        store.close()
    console.print(
        f"Embedding xong lượt này: {counts['saved_this_run']} vector mới. "
        f"Đã nhúng {counts['embedded']} / {counts['units_with_text']} đơn vị có chữ. "
        f"index {counts['index_id']}."
    )


@index_app.command("run")
def index_run(
    course: CourseOpt = None,
    models: ModelsFile = None,
    overrides: Overrides = None,
    force: ForceOpt = False,
    asr: Annotated[bool, typer.Option("--asr/--no-asr")] = True,
) -> None:
    """Ingest rồi embedding. Mỗi bước tự tiếp tục từ checkpoint."""
    store = IndexStore()
    try:
        result = ingest(
            store,
            course=course,
            force=force,
            asr=asr,
            models=models,
            progress=_progress(),
        )
    finally:
        store.close()
    console.print(
        f"Ingest: xử lý {result['processed']}, bỏ qua {result['skipped']}, lỗi {result['failed']}."
    )
    embed_cmd(models=models, overrides=overrides, force=force, limit=None, course=course)
    if result["failed"]:
        raise typer.Exit(code=1)


@index_app.command("merge")
def index_merge(
    incoming: Annotated[
        Path,
        typer.Option(
            "--from",
            help="Thư mục artifacts hoặc file index.sqlite của máy kia",
        ),
    ],
    course: CourseOpt = None,
    models: ModelsFile = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Chỉ kiểm tra, chưa ghi vào chỉ mục máy này"),
    ] = False,
) -> None:
    """Gom chỉ mục và ảnh của máy kia vào artifacts/index.sqlite trên máy này."""
    models = _models_or_local(models)
    hub = ModelHub.from_config(models, cache=False)
    index_id = index_id_for(hub.spec("embedding"))
    try:
        summary = merge_index(
            incoming,
            index_id=index_id,
            courses=course,
            dry_run=dry_run,
            progress=_progress(),
        )
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[red]Không gom được[/red] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(
        f"Gom xong: {summary['units']} đơn vị, {summary['vectors']} vector, "
        f"{summary['files']} file."
    )
    if not dry_run:
        console.print("Kiểm tra lại bằng: uv run rag status --models configs/models.local.yaml")


@app.command("status")
@index_app.command("status")
def index_status(models: ModelsFile = None) -> None:
    """Tiến độ ingest và embedding của model đang chọn."""
    hub = ModelHub.from_config(models, cache=False)
    spec = hub.spec("embedding")
    index_id = index_id_for(spec)
    store = IndexStore()
    try:
        counts = store.counts(index_id)
        errors = store.errors()
    finally:
        store.close()
    pending = max(counts["units_with_text"] - counts["embedded"], 0)
    table = Table(title=f"Index {spec.model} ({index_id})")
    table.add_column("Mục")
    table.add_column("Số", justify="right")
    for label, key in (
        ("File đã ingest", "files_done"),
        ("File lỗi", "files_error"),
        ("Đơn vị", "units"),
        ("Đơn vị có chữ", "units_with_text"),
        ("Đã embedding", "embedded"),
        ("Ảnh chờ caption", "image_units"),
        ("Trang ít chữ", "low_text_pages"),
    ):
        table.add_row(label, str(counts[key]))
    table.add_row("Còn phải embedding", str(pending))
    console.print(table)
    for path, error in errors[:20]:
        console.print(f"[red]{path}[/red]: {error}")
    console.print("Theo dõi tiến độ đang chạy: tail -f artifacts/progress.log")


@app.command("visual")
def visual_cmd(course: CourseOpt = None, force: ForceOpt = False) -> None:
    """Render trang PDF và lấy keyframe MP4. Mỗi file được checkpoint riêng."""
    progress = _progress()
    store = IndexStore()
    try:
        result = ingest_visual(store, course=course, force=force, progress=progress)
    finally:
        store.close()
    console.print(
        f"Visual: xử lý {result['processed']}, bỏ qua {result['skipped']}, lỗi {result['failed']}."
    )
    if result["failed"]:
        raise typer.Exit(code=1)


@app.command("caption")
def caption_cmd(
    course: CourseOpt = None, models: ModelsFile = None, overrides: Overrides = None
) -> None:
    """Mô tả ảnh chưa có chữ. Mỗi ảnh được lưu ngay, chạy lại sẽ bỏ qua ảnh đã xong."""
    models = _models_or_local(models)
    progress = _progress()
    _ensure_servers(models, ["chat-large"], progress)
    hub = ModelHub.from_config(models, overrides)
    store = IndexStore()
    try:
        result = run_sync(caption_images(store, hub, courses=course, progress=progress))
    finally:
        store.close()
    console.print(f"Caption: {result['captioned']} xong, {result['failed']} lỗi.")
    if result["failed"]:
        raise typer.Exit(code=1)


@app.command("ask")
def ask_cmd(
    question: Annotated[str, typer.Argument(help="Câu hỏi của sinh viên")],
    course: CourseOpt = None,
    models: ModelsFile = None,
) -> None:
    """Chạy luồng hỏi: BM25, dense, hybrid, rerank, rồi sinh câu trả lời có trích dẫn."""
    models = _models_or_local(models)
    courses = course or DEMO_COURSES
    progress = _progress()
    _ensure_servers(models, ["embed", "rerank", "chat-medium"], progress)
    hub = ModelHub.from_config(models)
    store = IndexStore()
    try:
        run_sync(ask(store, hub, question, courses, progress))
    finally:
        store.close()


@app.command("demo")
def demo_cmd(
    course: CourseOpt = None,
    models: ModelsFile = None,
) -> None:
    """Demo 2 môn: ingest, caption ảnh, embedding, rồi hỏi thử. In tiến độ từng bước."""
    models = _models_or_local(models)
    courses = course or DEMO_COURSES
    progress = _progress()
    progress.stage(f"Demo {', '.join(courses)}")
    progress("Có thể theo dõi thêm bằng: tail -f artifacts/progress.log")

    progress.stage("1/5 Ingest")
    store = IndexStore()
    try:
        result = ingest(store, course=courses, asr=False, models=models, progress=progress)
    finally:
        store.close()
    progress(
        "Ingest xong: "
        f"xử lý {result['processed']}, bỏ qua {result['skipped']}, lỗi {result['failed']}"
    )

    progress.stage("2/5 Caption ảnh")
    _ensure_servers(models, ["chat-large"], progress)
    hub = ModelHub.from_config(models)
    store = IndexStore()
    try:
        captioned = run_sync(caption_images(store, hub, courses=courses, progress=progress))
    finally:
        store.close()
    progress(f"Caption xong: {captioned['captioned']} ảnh, lỗi {captioned['failed']}")
    local.stop(local.load_manifest(), ["chat-large"])
    progress("Đã tắt server caption để nhường RAM")

    progress.stage("3/5 Embedding")
    embed_cmd(models=models, overrides=None, force=False, limit=None, course=courses)

    progress.stage("4/5 Hỏi trong phạm vi")
    ask_cmd("Ngăn xếp hoạt động theo nguyên tắc nào?", course=courses, models=models)

    progress.stage("5/5 Hỏi ngoài phạm vi")
    ask_cmd("Thời tiết ngày mai ở Hà Nội thế nào?", course=courses, models=models)
    progress.stage("Demo xong")


qa_app = typer.Typer(no_args_is_help=True, help="Sinh bộ câu hỏi đánh giá")
app.add_typer(qa_app, name="qa")


@qa_app.command("generate")
def qa_generate_cmd(models: ModelsFile = None) -> None:
    """Sinh câu hỏi IT002/IT003 theo 5 nhóm của Option A. Mỗi câu được checkpoint."""
    models = _models_or_local(models)
    progress = _progress()
    progress.stage("Sinh bộ câu hỏi theo phân bố Option A")
    _ensure_servers(models, ["chat-large", "embed"], progress)
    hub = ModelHub.from_config(models)
    items = run_sync(generate_questions(hub, progress))
    path = save_questions(items)
    in_scope = sum(not item["off_topic"] for item in items)
    progress(
        f"Đã ghi {len(items)} câu vào {path}: "
        f"{in_scope} trong phạm vi, {len(items) - in_scope} ngoài phạm vi"
    )


@app.command("eval")
def eval_cmd(
    course: CourseOpt = None,
    models: ModelsFile = None,
    name: Annotated[
        str, typer.Option("--name", help="Thư mục kết quả trong eval/runs")
    ] = "demo-local",
    questions_file: Annotated[
        Path | None,
        typer.Option("--questions", help="File câu hỏi JSONL"),
    ] = None,
) -> None:
    """Chạy phần 1 (4 cấu hình truy vấn) và phần 2 (mọi cấu hình × 3 model sinh)."""
    models = _models_or_local(models)
    courses = course or DEMO_COURSES
    progress = _progress()
    question_path = questions_file or (PROJECT_ROOT / "eval" / "data" / "demo_qa.jsonl")
    if not question_path.is_absolute():
        question_path = PROJECT_ROOT / question_path
    questions = load_questions(question_path)
    progress(f"Bộ câu hỏi: {question_path}")
    run_dir = PROJECT_ROOT / "eval" / "runs" / name
    run_dir.mkdir(parents=True, exist_ok=True)
    checkpoints = Checkpoints(run_dir / "checkpoint.sqlite")
    progress.stage(f"Eval {', '.join(courses)}: {len(questions)} câu")
    try:
        progress.stage("Phần 1: truy vấn")
        _ensure_servers(models, ["embed", "rerank"], progress)
        hub = ModelHub.from_config(models)
        store = IndexStore()
        try:
            retrieved = run_sync(
                retrieve_all(store, hub, questions, courses, checkpoints, progress)
            )
        finally:
            store.close()
        retrieval_rows = score_retrieval(questions, retrieved)
        group_rows = score_retrieval_groups(questions, retrieved)
        for row in retrieval_rows:
            progress(f"{row['config']} Hit@{row['k']} = {row['hit']:.3f}")

        progress.stage("Phần 2: sinh câu trả lời")
        local.stop(local.load_manifest(), ["rerank"])
        servers = {
            "generators.small": "chat-small",
            "generators.medium": "chat-medium",
            "generators.large": "chat-large",
        }
        for generator in GENERATORS:
            local.stop(local.load_manifest(), ["chat-small", "chat-medium", "chat-large"])
            _ensure_servers(models, ["embed", servers[generator]], progress)
            hub = ModelHub.from_config(models)
            run_sync(generate_grid(hub, questions, retrieved, checkpoints, progress, generator))

        progress.stage("Phần 2: judge")
        local.stop(local.load_manifest(), ["chat-small", "chat-medium", "chat-large"])
        _ensure_servers(models, ["chat-large"], progress)
        hub = ModelHub.from_config(models)
        answer_rows = run_sync(judge_grid(hub, questions, checkpoints, progress, retrieved))
        report = write_report(
            run_dir,
            retrieval_rows,
            answer_rows,
            {
                "courses": courses,
                "models": str(models or "configs/models.yaml"),
                "n_questions": len(questions),
                "n_in_scope": sum(not item["off_topic"] for item in questions),
                "n_off_topic": sum(item["off_topic"] for item in questions),
                "questions": str(question_path.relative_to(PROJECT_ROOT)),
            },
            groups=group_rows,
        )
        progress(f"Đã ghi báo cáo {report}")
        console.print(report.read_text(encoding="utf-8"))
    finally:
        checkpoints.close()
    _ = CONFIGS


if __name__ == "__main__":
    app()

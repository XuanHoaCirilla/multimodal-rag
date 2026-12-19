"""Command line entry point: `uv run rag ...`."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from rag import local
from rag.core.config import load_models_config, resolve_models_file
from rag.models.base import ChatMessage, run_sync
from rag.models.hub import ModelHub

app = typer.Typer(no_args_is_help=True, help="Trợ lý học tập RAG đa phương thức")
models_app = typer.Typer(no_args_is_help=True, help="Xem và kiểm tra model của từng role")
local_app = typer.Typer(no_args_is_help=True, help="Tải và chạy model offline để test")
app.add_typer(models_app, name="models")
app.add_typer(local_app, name="local")
console = Console()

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


if __name__ == "__main__":
    app()

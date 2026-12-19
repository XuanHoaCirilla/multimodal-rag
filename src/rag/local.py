"""Download and run the offline stand-in models listed in configs/local-models.yaml."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import yaml
from pydantic import BaseModel, Field

from rag.core.config import PROJECT_ROOT

DEFAULT_MANIFEST = PROJECT_ROOT / "configs" / "local-models.yaml"
RUN_DIR = PROJECT_ROOT / "artifacts" / "local"


class Download(BaseModel):
    repo: str
    files: list[str]


class Server(BaseModel):
    name: str
    port: int
    model: str  # path under models_dir: <repo>/<file>
    alias: str
    mmproj: str | None = None
    args: list[str] = Field(default_factory=list)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


class Manifest(BaseModel):
    models_dir: Path
    downloads: list[Download]
    servers: list[Server]

    def path(self, relative: str) -> Path:
        root = self.models_dir if self.models_dir.is_absolute() else PROJECT_ROOT / self.models_dir
        return root / relative

    def select(self, names: list[str] | None) -> list[Server]:
        if not names:
            return self.servers
        unknown = set(names) - {s.name for s in self.servers}
        if unknown:
            raise KeyError(f"Không có server: {', '.join(sorted(unknown))}")
        return [s for s in self.servers if s.name in names]


def load_manifest(path: Path | None = None) -> Manifest:
    data = yaml.safe_load((path or DEFAULT_MANIFEST).read_text(encoding="utf-8"))
    return Manifest.model_validate(data)


def download(manifest: Manifest, token: str | None = None) -> Iterator[Path]:
    """Download every file in the manifest; files already present are not fetched again."""
    from huggingface_hub import hf_hub_download

    for item in manifest.downloads:
        for filename in item.files:
            yield Path(
                hf_hub_download(
                    repo_id=item.repo,
                    filename=filename,
                    local_dir=manifest.path(item.repo),
                    token=token or os.environ.get("HF_TOKEN"),
                )
            )


def _pid_file(server: Server) -> Path:
    return RUN_DIR / f"{server.name}.pid"


def _pid(server: Server) -> int | None:
    file = _pid_file(server)
    if not file.exists():
        return None
    pid = int(file.read_text())
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        file.unlink()
        return None
    return pid


def healthy(server: Server) -> bool:
    try:
        return httpx.get(f"{server.url}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


def start(manifest: Manifest, names: list[str] | None = None, wait_s: float = 180) -> list[str]:
    """Start llama-server for each selected server and wait until it reports healthy."""
    binary = shutil.which("llama-server")
    if binary is None:
        raise RuntimeError("Không tìm thấy llama-server; cài bằng: brew install llama.cpp")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    started: list[Server] = []
    for server in manifest.select(names):
        if _pid(server) is not None:
            continue
        model = manifest.path(server.model)
        if not model.exists():
            problems.append(f"{server.name}: thiếu {model}; chạy `rag local download` trước")
            continue
        command = [binary, "--model", str(model), "--host", "127.0.0.1"]
        command += ["--port", str(server.port), "--alias", server.alias, "--no-webui"]
        if server.mmproj:
            command += ["--mmproj", str(manifest.path(server.mmproj))]
        command += server.args
        log = (RUN_DIR / f"{server.name}.log").open("ab")
        process = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        _pid_file(server).write_text(str(process.pid))
        started.append(server)

    deadline = time.monotonic() + wait_s
    for server in started:
        while not healthy(server):
            if _pid(server) is None:
                problems.append(
                    f"{server.name}: tiến trình đã dừng, xem {RUN_DIR / server.name}.log"
                )
                break
            if time.monotonic() > deadline:
                problems.append(f"{server.name}: chưa sẵn sàng sau {wait_s:.0f}s")
                break
            time.sleep(1)
    return problems


def stop(manifest: Manifest, names: list[str] | None = None) -> list[str]:
    stopped = []
    for server in manifest.select(names):
        pid = _pid(server)
        if pid is not None:
            os.kill(pid, signal.SIGTERM)
            _pid_file(server).unlink(missing_ok=True)
            stopped.append(server.name)
    return stopped


def status(manifest: Manifest) -> list[tuple[Server, int | None, bool]]:
    return [(s, _pid(s), healthy(s)) for s in manifest.servers]

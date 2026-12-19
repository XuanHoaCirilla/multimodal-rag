"""Terminal progress lines that flush immediately, plus a log file to tail."""

from __future__ import annotations

import time
from pathlib import Path

from rag.core.config import PROJECT_ROOT

LOG_PATH = PROJECT_ROOT / "artifacts" / "progress.log"


class Progress:
    def __init__(self, printer, log_path: Path | None = LOG_PATH):
        self.printer = printer
        self.log_path = log_path
        self.started = time.monotonic()
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, message: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        self.printer(line)
        if self.log_path is not None:
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
                handle.flush()

    def stage(self, name: str) -> None:
        self(f"=== {name} ===")

    def step(self, done: int, total: int, message: str, started: float | None = None) -> None:
        total = max(total, 1)
        pct = 100.0 * done / total
        eta = ""
        if started is not None and done:
            elapsed = time.monotonic() - started
            remain = elapsed * (total - done) / done
            eta = f", còn khoảng {remain:.0f}s"
        self(f"[{done}/{total} {pct:.0f}%{eta}] {message}")

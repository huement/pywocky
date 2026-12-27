"""Subprocess streaming helper and floating console LogWindow."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from textual.app import ComposeResult
from textual.geometry import Size
from textual.widgets import RichLog
from textual_window import Window


def stream_command(
    cmd: list[str],
    cwd: Path,
    emit: Callable[[str], None],
    env: dict[str, str] | None = None,
) -> int:
    """Run a command and stream stdout+stderr line by line to emit."""
    process = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    if process.stdout is not None:
        for line in process.stdout:
            emit(line.rstrip("\r\n"))
    return process.wait()


class LogWindow(Window):
    """Floating console. Starts minimized, opens to ~75% of screen when triggered."""

    DEFAULT_CSS = """
    LogWindow {
        position: absolute;
    }
    LogWindow #content_pane {
        align-horizontal: left;
        align-vertical: top;
        padding: 0 0 0 1;
    }
    LogWindow RichLog {
        width: 1fr;
        height: 1fr;
        background: black;
        color: white;
    }
    """

    def __init__(self) -> None:
        super().__init__(
            id="console_window",
            name="Console",
            icon="📋",
            mode="permanent",
            start_open=False,
            allow_resize=True,
            allow_maximize=True,
            menu_options={"Clear log": self.clear_log},
        )

    def compose(self) -> ComposeResult:
        yield RichLog(highlight=True, markup=True, id="console-log")

    def clear_log(self) -> None:
        self.query_one("#console-log", RichLog).clear()

    def write_plain(self, line: str) -> None:
        """Write raw subprocess output safely (escaping Rich markup brackets)."""
        safe = line.replace("[", "\\[")
        self.query_one("#console-log", RichLog).write(safe)

    def write_markup(self, line: str) -> None:
        """Write styled Rich markup to the console."""
        self.query_one("#console-log", RichLog).write(line)

    async def _calculate_all_sizes(self) -> tuple[Size, Size, Size]:
        _size, min_size, max_size = await super()._calculate_all_sizes()
        parent = self.parent
        assert parent is not None
        width = min(max(min_size.width, int(parent.size.width * 0.75)), max_size.width)
        height = min(max(min_size.height, int(parent.size.height * 0.75)), max_size.height)
        return Size(width, height), min_size, max_size

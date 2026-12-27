"""Outputs browser tab (Bare Bones Studio ResultsScreen style)."""

from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DirectoryTree, Label, Static

from pywocky.paths import DOWNLOADS_DIR, OUTPUT_IMAGES_DIR, REPO_ROOT, TTS_DIR


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


class OutputsPane(Vertical):
    """Browse generated images, downloads, and TTS audio without leaving PyWocky."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.selected: Path | None = None

    def _start_dir(self) -> Path:
        for candidate in (OUTPUT_IMAGES_DIR, DOWNLOADS_DIR, TTS_DIR / "data", REPO_ROOT):
            if candidate.is_dir():
                return candidate
        return REPO_ROOT

    def compose(self) -> ComposeResult:
        with Horizontal(id="outputs-bar"):
            yield Button("Output Images", id="dir__images", classes="dir-btn")
            yield Button("Downloads", id="dir__downloads", classes="dir-btn")
            yield Button("TTS Audio", id="dir__tts", classes="dir-btn")
            yield Button("Repo Root", id="dir__root", classes="dir-btn")
            yield Button("Refresh", id="dir__refresh", classes="dir-btn")

        with Horizontal(id="outputs-body"):
            yield DirectoryTree(str(self._start_dir()), id="outputs-tree")
            with Vertical(id="file-pane"):
                yield Label("FILE INFO")
                yield Static("Select a file to inspect it.", id="file-info")
                with Horizontal(id="file-actions"):
                    yield Button("Open", id="open-file", variant="primary")
                    yield Button("Reveal in Finder", id="reveal-file")

    def _switch_root(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        tree = self.query_one("#outputs-tree", DirectoryTree)
        tree.path = str(path)
        tree.reload()

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        path = Path(event.path)
        self.selected = path
        try:
            stat = path.stat()
            stamp = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            size = _human_size(stat.st_size)
            self.query_one("#file-info", Static).update(
                f"[bold #00e5ff]{path.name}[/]\n\nPath: {path}\nSize: {size}\nModified: {stamp}"
            )
        except OSError as exc:
            self.query_one("#file-info", Static).update(f"Could not stat file: {exc}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid == "dir__images":
            event.stop()
            self._switch_root(OUTPUT_IMAGES_DIR)
        elif bid == "dir__downloads":
            event.stop()
            self._switch_root(DOWNLOADS_DIR)
        elif bid == "dir__tts":
            event.stop()
            self._switch_root(TTS_DIR / "data")
        elif bid == "dir__root":
            event.stop()
            self._switch_root(REPO_ROOT)
        elif bid == "dir__refresh":
            event.stop()
            self.query_one("#outputs-tree", DirectoryTree).reload()
        elif bid == "open-file":
            event.stop()
            if self.selected and self.selected.exists():
                subprocess.Popen(["open", str(self.selected)])
            else:
                self.query_one("#file-info", Static).update("No file selected.")
        elif bid == "reveal-file":
            event.stop()
            if self.selected and self.selected.exists():
                subprocess.Popen(["open", "-R", str(self.selected)])
            else:
                self.query_one("#file-info", Static).update("No file selected.")

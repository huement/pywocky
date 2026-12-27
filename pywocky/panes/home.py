"""Home / title screen pane with pixel-art pywocky_logo.jpeg."""

from __future__ import annotations

import shutil
import sys

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Static

from pywocky import __version__
from pywocky.banner import PixelLogoBanner
from pywocky.paths import TTS_DIR, find_node_modules_dir, find_ytdlp


def _status_summary() -> str:
    """Build a compact runtime capability strip for the home screen."""
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    pills: list[str] = [f"[bold #00e5ff]●[/]  Python {py_ver}"]

    has_kokoro = (TTS_DIR / "voices" / "kokoro-v1.0.onnx").exists()
    pills.append(
        "[bold #00ff66]●[/]  Kokoro ONNX" if has_kokoro else "[bold yellow]○[/]  Kokoro (auto-download)"
    )

    pills.append("[bold #00ff66]●[/]  yt-dlp" if find_ytdlp() else "[bold red]✘[/]  yt-dlp")
    pills.append("[bold #00ff66]●[/]  ffmpeg" if shutil.which("ffmpeg") else "[bold red]✘[/]  ffmpeg")

    has_kick = bool(shutil.which("node")) and (find_node_modules_dir() is not None)
    pills.append(
        "[bold #00ff66]●[/]  Kick/Puppeteer" if has_kick else "[bold yellow]○[/]  Kick (needs npm install)"
    )
    return "    ".join(pills)


class HomePane(Vertical):
    """Centered pixel-art splash screen and quick-jump launcher."""

    def compose(self) -> ComposeResult:
        with Vertical(id="home-center"):
            yield PixelLogoBanner(id="home-logo")
            yield Static("───  AV ORCHESTRATOR SUITE  ───", id="home-tagline")
            yield Static(f"ver {__version__}  •  unified venv  •  media + grabber + tts", id="home-version")
            yield Static(_status_summary(), id="home-status")
            with Horizontal(id="home-nav"):
                yield Button("[2] Media Tools", id="nav__tools", classes="home-btn")
                yield Button("[3] Spear of A-Log", id="nav__spear", classes="home-btn spear-accent")
                yield Button("[4] TTS Blendr", id="nav__tts", classes="home-btn tts-accent")
                yield Button("[5] Outputs", id="nav__outputs", classes="home-btn")

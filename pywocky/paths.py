"""Shared repository paths and submodule bootstrap."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent / "tools"
SUBMODULES_DIR = REPO_ROOT / "submodules"
SPEAR_DIR = SUBMODULES_DIR / "spear-of-a-log"
TTS_DIR = SUBMODULES_DIR / "tts-blendr"
LOGO_PATH = REPO_ROOT / "pywocky_logo.jpeg"
DOWNLOADS_DIR = REPO_ROOT / "downloads"
OUTPUT_IMAGES_DIR = REPO_ROOT / "output_images"


def ensure_submodules_on_path() -> None:
    """Make submodule src/ packages importable from the single unified venv."""
    for src_dir in (SPEAR_DIR / "src", TTS_DIR / "src"):
        src_str = str(src_dir)
        if src_dir.is_dir() and src_str not in sys.path:
            sys.path.insert(0, src_str)


def unified_python() -> str:
    """Return the main unified .venv Python interpreter."""
    for candidate in (
        REPO_ROOT / ".venv" / "bin" / "python",
        REPO_ROOT / ".venv" / "bin" / "python3",
    ):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def find_ytdlp() -> str | None:
    """Locate yt-dlp, preferring the unified .venv binary."""
    venv_bin = REPO_ROOT / ".venv" / "bin" / "yt-dlp"
    if venv_bin.exists():
        return str(venv_bin)
    return shutil.which("yt-dlp")


def find_node_modules_dir() -> Path | None:
    """Find Puppeteer node_modules for Spear of A-Log's Kick manifest script."""
    candidates = [
        SPEAR_DIR / "node_modules",
        REPO_ROOT / "node_modules",
        REPO_ROOT.parent / "kick_grabber" / "node_modules",
    ]
    for path in candidates:
        if (path / "puppeteer").exists():
            return path
    return None

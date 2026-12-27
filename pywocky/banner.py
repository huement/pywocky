"""Pixel-art home screen logo renderer for pywocky_logo.jpeg."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image
from rich.style import Style
from rich.text import Text
from textual import events
from textual.widgets import Static

from pywocky.paths import LOGO_PATH

FALLBACK_BANNER = """[bold cyan]█▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀█[/bold cyan]
[bold cyan]█[/bold cyan]  [bold bright_white]▛▌ ▌▌ ▌▖▌ ▛▌ ▛▘ ▙▘ ▌▌[/bold bright_white]  [bold cyan]█[/bold cyan]
[bold cyan]█[/bold cyan]  [bold bright_white]▙▌ ▙▌ ▚▚▘ ▙▌ ▙▖ ▛▖ ▙▌[/bold bright_white]  [bold cyan]█[/bold cyan]
[bold cyan]█[/bold cyan]  [bold bright_white]▌  ▄▌              ▄▌[/bold bright_white]  [bold cyan]█[/bold cyan]
[bold cyan]▉▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▉[/bold cyan]"""


def _crop_to_content(image: Image.Image) -> Image.Image:
    """Trim uniform dark outer border and separate tiny bottom tagline from the logo art."""
    rgb = image.convert("RGB")
    bg_r, bg_g, bg_b = rgb.getpixel((4, 4))
    # Exclude the bottom 18% where the small text tagline sits; we render that as crisp text.
    upper = rgb.crop((0, 0, rgb.width, int(rgb.height * 0.80)))
    probe_w = min(upper.width, 400)
    probe_h = max(1, int(upper.height * (probe_w / upper.width)))
    probe = upper.resize((probe_w, probe_h), Image.Resampling.BOX)
    px = probe.load()

    def is_fg(x: int, y: int) -> bool:
        r, g, b = px[x, y]
        return abs(r - bg_r) + abs(g - bg_g) + abs(b - bg_b) > 48

    xs = [x for x in range(probe_w) if any(is_fg(x, y) for y in range(probe_h))]
    ys = [y for y in range(probe_h) if any(is_fg(x, y) for x in range(probe_w))]
    if not xs or not ys:
        return upper

    sx = upper.width / probe_w
    sy = upper.height / probe_h
    pad_x = int(upper.width * 0.01)
    pad_y = int(upper.height * 0.015)
    left = max(0, int(xs[0] * sx) - pad_x)
    right = min(upper.width, int((xs[-1] + 1) * sx) + pad_x)
    top = max(0, int(ys[0] * sy) - pad_y)
    bottom = min(upper.height, int((ys[-1] + 1) * sy) + pad_y)
    return upper.crop((left, top, right, bottom))


def _quantize_bg(r: int, g: int, b: int, bg: tuple[int, int, int]) -> str:
    """Snap dark background pixels to pure black so the logo blends into Screen."""
    if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) < 34:
        return "#000000"
    return f"#{r:02x}{g:02x}{b:02x}"


@lru_cache(maxsize=16)
def render_logo_pixel_art(
    width_cols: int = 92,
    max_height_rows: int = 20,
    logo_path: Path = LOGO_PATH,
) -> Text | str:
    """Render pywocky_logo.jpeg as crisp TrueColor half-block pixel art."""
    if not logo_path.exists():
        return FALLBACK_BANNER

    try:
        raw = Image.open(logo_path).convert("RGB")
        bg = raw.getpixel((4, 4))
        cropped = _crop_to_content(raw)

        aspect = cropped.height / max(1, cropped.width)
        cols = max(36, width_cols)
        # Terminal cells are ~1:2 (w:h), so 2 vertical pixels per row yields square pixels.
        px_h = max(4, int(round(cols * aspect)))
        max_px_h = max(4, max_height_rows * 2)
        if px_h > max_px_h:
            px_h = max_px_h
            cols = max(36, int(round(px_h / max(0.01, aspect))))

        if px_h % 2 == 1:
            px_h += 1

        scaled = cropped.resize((cols, px_h), Image.Resampling.LANCZOS)
        pixels = scaled.load()

        art = Text()
        for y in range(0, px_h, 2):
            if y > 0:
                art.append("\n")
            for x in range(cols):
                tr, tg, tb = pixels[x, y]
                br, bg_c, bb = pixels[x, y + 1]
                top_hex = _quantize_bg(tr, tg, tb, bg)
                bot_hex = _quantize_bg(br, bg_c, bb, bg)
                if top_hex == "#000000" and bot_hex == "#000000":
                    art.append(" ", style=Style(bgcolor="#000000"))
                elif top_hex == bot_hex:
                    art.append("█", style=Style(color=top_hex, bgcolor=top_hex))
                else:
                    art.append("▀", style=Style(color=top_hex, bgcolor=bot_hex))
        return art
    except Exception:
        return FALLBACK_BANNER


class PixelLogoBanner(Static):
    """Responsive pixel-art logo widget rendered from pywocky_logo.jpeg."""

    def __init__(self, **kwargs) -> None:
        super().__init__(render_logo_pixel_art(92, 18), **kwargs)
        self._last_dims: tuple[int, int] = (92, 18)

    def on_mount(self) -> None:
        self._refit()

    def on_resize(self, _event: events.Resize) -> None:
        self._refit()

    def _refit(self) -> None:
        scr = self.screen.size if self.is_attached else None
        avail_w = scr.width if scr and scr.width > 0 else 100
        avail_h = scr.height if scr and scr.height > 0 else 36
        target_w = max(48, min(96, avail_w - 10))
        target_rows = max(12, min(19, avail_h - 15))
        dims = (target_w, target_rows)
        if dims != self._last_dims:
            self._last_dims = dims
            self.update(render_logo_pixel_art(target_w, target_rows))

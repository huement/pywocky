#!/usr/bin/env python3
"""Batch-reformat images in a folder to a single extension (png / jpg / webp)."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

SOURCE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
FORMAT_MAP = {
    "png": ("PNG", ".png"),
    "jpg": ("JPEG", ".jpg"),
    "jpeg": ("JPEG", ".jpg"),
    "webp": ("WEBP", ".webp"),
}


def _flatten_rgba_to_rgb(img: Image.Image, background=(255, 255, 255)) -> Image.Image:
    rgba = img.convert("RGBA")
    canvas = Image.new("RGB", rgba.size, background)
    canvas.paste(rgba, mask=rgba.split()[-1])
    return canvas


def _prepare_jpeg(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        return _flatten_rgba_to_rgb(img)
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _prepare_webp(img: Image.Image) -> Image.Image:
    if img.mode not in ("RGB", "RGBA", "L", "LA"):
        return img.convert("RGBA" if "transparency" in img.info else "RGB")
    return img


def _prepare_png(img: Image.Image, png_mode: str) -> Image.Image:
    """png_mode: '8' (palette) or '24' (truecolor / RGBA when alpha is present)."""
    if png_mode == "8":
        # Preserve alpha when present; otherwise RGB → 256-color palette.
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            try:
                return rgba.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
            except Exception:
                return rgba.quantize(colors=256)
        rgb = img.convert("RGB")
        try:
            return rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
        except Exception:
            return rgb.quantize(colors=256)

    # PNG-24 truecolor: keep alpha as PNG-32 when useful, else RGB.
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        # Drop alpha channel if fully opaque
        if all(a == 255 for a in rgba.getchannel("A").getdata()):
            return rgba.convert("RGB")
        return rgba
    if img.mode == "P":
        return img.convert("RGB")
    if img.mode not in ("RGB", "L"):
        return img.convert("RGB")
    if img.mode == "L":
        return img.convert("RGB")
    return img


def convert_folder(
    target_dir: Path,
    out_format: str,
    quality: int = 85,
    png_mode: str = "24",
    keep_originals: bool = False,
) -> int:
    if out_format not in FORMAT_MAP:
        print(f"Error: unsupported format '{out_format}'. Use png, jpg, or webp.")
        return 1

    if not target_dir.is_dir():
        print(f"Error: directory '{target_dir}' does not exist.")
        return 1

    png_mode = "8" if str(png_mode) == "8" else "24"
    quality = max(0, min(100, int(quality)))

    pillow_format, out_ext = FORMAT_MAP[out_format]
    files = sorted(
        p
        for p in target_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SOURCE_EXTS
    )
    if not files:
        print(f"No images found in '{target_dir}'.")
        return 0

    converted = 0
    skipped = 0
    failed = 0

    if out_format == "png":
        mode_label = f"PNG-{png_mode}"
    elif out_format in ("jpg", "jpeg", "webp"):
        mode_label = f"{out_ext} quality={quality}"
    else:
        mode_label = out_ext

    print(f"Cleaning up {len(files)} image(s) in {target_dir} → {mode_label}")
    print("-" * 40)

    for src in files:
        if src.suffix.lower() == out_ext:
            skipped += 1
            print(f"Skip (already {out_ext}): {src.name}")
            continue

        dest = src.with_suffix(out_ext)
        if dest.exists() and dest.resolve() != src.resolve():
            print(f"  [x] Skip {src.name}: target already exists ({dest.name})")
            failed += 1
            continue

        try:
            with Image.open(src) as img:
                img.load()
                if pillow_format == "JPEG":
                    prepared = _prepare_jpeg(img)
                    save_kwargs = {"quality": quality, "optimize": True}
                elif pillow_format == "WEBP":
                    prepared = _prepare_webp(img)
                    save_kwargs = {"quality": quality, "method": 6}
                else:
                    prepared = _prepare_png(img, png_mode)
                    save_kwargs = {"optimize": True}

                prepared.save(dest, format=pillow_format, **save_kwargs)

            print(f"Converted: {src.name} → {dest.name}")
            converted += 1

            if not keep_originals and src.resolve() != dest.resolve():
                src.unlink()
                print(f"  Removed original: {src.name}")
        except Exception as exc:
            failed += 1
            print(f"  [x] Failed {src.name}: {exc}")

    print("-" * 40)
    print(f"Done. Converted: {converted}  Skipped: {skipped}  Failed: {failed}")
    return 1 if failed and not converted else 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reformat all images in a folder to png, jpg, or webp"
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="Target folder of images (default: current dir)",
    )
    parser.add_argument(
        "--format",
        dest="out_format",
        choices=["png", "jpg", "webp"],
        default="png",
        help="Output image extension",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=85,
        help="JPEG/WebP quality 0-100 (ignored for PNG)",
    )
    parser.add_argument(
        "--png-mode",
        choices=["8", "24"],
        default="24",
        help="PNG color depth: 8=palette, 24=truecolor (ignored for JPG/WebP)",
    )
    parser.add_argument(
        "--keep-originals",
        action="store_true",
        help="Keep source files after converting (default: delete originals)",
    )
    args = parser.parse_args()
    raise SystemExit(
        convert_folder(
            Path(args.directory).expanduser().resolve(),
            args.out_format,
            quality=args.quality,
            png_mode=args.png_mode,
            keep_originals=args.keep_originals,
        )
    )


if __name__ == "__main__":
    main()

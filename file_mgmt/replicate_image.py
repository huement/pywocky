#!/usr/bin/env python3
"""Generate an image with Replicate from a prompt, or from a prompt plus an image.

The token is REPLICATE_API_TOKEN, from the environment or the .env next to this
repo. Progress goes to stderr. The saved file path is the only thing on stdout,
so a one-liner can capture it.

    python3 file_mgmt/replicate_image.py "a glass potion bottle on black"
    python3 file_mgmt/replicate_image.py "paint this as a game icon" -i photo.png -o out/icon.png
    python3 file_mgmt/replicate_image.py --prompt "a red cube" --model black-forest-labs/flux-schnell
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.replicate.com/v1"
USER_AGENT = "pywocky-replicate/1.0"
DEFAULT_MODEL = "google/nano-banana"
IMAGE_KEYS = ("image_input", "input_image", "image", "init_image")
MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


def load_env() -> None:
    root = Path(__file__).resolve().parents[1]
    load_env_file(root / ".env")
    cwd_env = Path.cwd() / ".env"
    if cwd_env.resolve() != (root / ".env").resolve():
        load_env_file(cwd_env)


def need_token() -> str:
    token = os.environ.get("REPLICATE_API_TOKEN", "").strip()
    if not token:
        sys.exit("REPLICATE_API_TOKEN is missing. Add it to the .env in the project root.")
    return token


def api(method: str, url: str, token: str, payload: dict | None = None, extra_headers: dict | None = None, timeout: int = 180) -> tuple[int, bytes]:
    data = None if payload is None else json.dumps(payload).encode()
    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def api_json(method: str, url: str, token: str, payload: dict | None = None, extra_headers: dict | None = None, timeout: int = 180) -> dict:
    last_error = "no response"
    for attempt in range(5):
        try:
            status, body = api(method, url, token, payload, extra_headers, timeout)
        except urllib.error.URLError as exc:
            last_error = str(exc.reason)
            time.sleep(2 * (attempt + 1))
            continue
        if status == 429 or status >= 500:
            last_error = error_text(body) or f"HTTP {status}"
            time.sleep(5 * (attempt + 1))
            continue
        if status >= 400:
            raise RuntimeError(f"Replicate {status}: {error_text(body)}")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Replicate returned non-JSON ({status})") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Replicate returned unexpected JSON ({status})")
        return parsed
    raise RuntimeError(f"Replicate kept failing: {last_error}")


def error_text(body: bytes) -> str:
    text = body.decode(errors="replace").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text[:500]
    if isinstance(data, dict):
        detail = data.get("detail") or data.get("error") or data.get("title") or text
        return str(detail)[:500]
    return text[:500]


def input_schema(model: str, token: str) -> tuple[dict, list[str]] | None:
    try:
        data = api_json("GET", f"{API}/models/{model}", token, timeout=60)
    except (RuntimeError, urllib.error.URLError) as exc:
        log(f"warning: could not read the model schema, sending the usual inputs: {exc}")
        return None
    version = data.get("latest_version") or {}
    schemas = (version.get("openapi_schema") or {}).get("components", {}).get("schemas", {})
    input_spec = schemas.get("Input", {})
    props = input_spec.get("properties", {})
    required = [key for key in input_spec.get("required", []) if isinstance(key, str)]
    if not isinstance(props, dict):
        return None
    resolved = {}
    for key, prop in props.items():
        if not isinstance(prop, dict):
            continue
        enum = prop.get("enum")
        prop_type = prop.get("type") or ""
        refs = [prop.get("$ref")]
        refs += [item.get("$ref") for item in prop.get("allOf", []) if isinstance(item, dict)]
        for ref in refs:
            if not isinstance(ref, str):
                continue
            target = schemas.get(ref.rsplit("/", 1)[-1], {})
            if isinstance(target, dict):
                enum = target.get("enum") or enum
                prop_type = prop_type or target.get("type") or ""
        resolved[key] = {"type": prop_type, "enum": enum, "default": prop.get("default")}
    return resolved, required


def image_reference(value: str) -> tuple[str, str]:
    """Return (uri sent to Replicate, short label for logs)."""
    if value.startswith(("http://", "https://")):
        return value, value
    path = Path(value).expanduser()
    if not path.is_file():
        sys.exit(f"image not found: {path}")
    mime = MIME.get(path.suffix.lower())
    if mime is None:
        sys.exit(f"unsupported image type {path.suffix or '(none)'}: {path}")
    raw = path.read_bytes()
    if len(raw) > 20 * 1024 * 1024:
        sys.exit(f"{path} is {len(raw) / 1_000_000:.1f} MB. Keep input images under 20 MB.")
    uri = f"data:{mime};base64," + base64.b64encode(raw).decode()
    return uri, f"{path} ({len(raw)} bytes)"


def choose(props: dict | None, key: str, value: str) -> str | None:
    if value == "":
        return None
    if props is None:
        return value
    spec = props.get(key)
    if spec is None:
        log(f"warning: {key} is not an input on this model, skipped")
        return None
    enum = spec.get("enum")
    if enum and value not in enum:
        log(f"warning: {value!r} is not allowed for {key}, skipped")
        return None
    return value


def build_input(args: argparse.Namespace, schema: tuple[dict, list[str]] | None, prompt: str) -> dict:
    props = schema[0] if schema else None
    payload: dict = {"prompt": prompt}
    if props is not None and "prompt" not in props:
        sys.exit("this model has no prompt input")

    images = [image_reference(item) for item in args.image]
    if images:
        if props is None:
            key = "image_input"
            as_list = True
            log("warning: schema unavailable, sending images as image_input")
        else:
            key = next((name for name in IMAGE_KEYS if name in props), "")
            if not key:
                names = ", ".join(sorted(props)) or "(none)"
                sys.exit(f"this model does not take an image. Inputs: {names}")
            as_list = props[key].get("type") == "array" or key == "image_input"
        uris = [uri for uri, _label in images]
        if as_list:
            payload[key] = uris
        elif len(uris) > 1:
            sys.exit(f"this model takes one image ({key}). Pass a single --image.")
        else:
            payload[key] = uris[0]
        log("images: " + ", ".join(label for _uri, label in images))

    aspect = choose(props, "aspect_ratio", args.aspect_ratio)
    if aspect:
        payload["aspect_ratio"] = aspect
    output_format = choose(props, "output_format", args.output_format)
    if output_format:
        payload["output_format"] = output_format
    if args.resolution:
        resolution = choose(props, "resolution", args.resolution)
        if resolution:
            payload["resolution"] = resolution
    if args.seed is not None:
        if props is not None and "seed" not in props:
            log("warning: seed is not an input on this model, skipped")
        else:
            payload["seed"] = args.seed
    if schema is not None:
        missing = [key for key in schema[1] if key not in payload]
        if missing:
            sys.exit("this model also needs: " + ", ".join(missing))
    return payload


def redact(payload: dict) -> dict:
    shown = {}
    for key, value in payload.items():
        if key in IMAGE_KEYS:
            count = len(value) if isinstance(value, list) else 1
            shown[key] = f"<{count} image(s)>"
        else:
            shown[key] = value
    return shown


def output_urls(output) -> list[str]:
    if isinstance(output, str) and output:
        return [output]
    if isinstance(output, list):
        urls = []
        for item in output:
            if isinstance(item, str) and item:
                urls.append(item)
            elif isinstance(item, dict) and item.get("url"):
                urls.append(str(item["url"]))
        return urls
    if isinstance(output, dict) and output.get("url"):
        return [str(output["url"])]
    return []


def generate(model: str, token: str, payload: dict, deadline: float) -> list[str]:
    prediction = api_json(
        "POST",
        f"{API}/models/{model}/predictions",
        token,
        {"input": payload},
        {"Prefer": "wait=60"},
    )
    last_status = None
    while prediction.get("status") in ("starting", "processing"):
        status = prediction.get("status")
        if status != last_status:
            log(f"status: {status}")
            last_status = status
        if time.time() > deadline:
            raise RuntimeError("prediction timed out")
        time.sleep(2)
        urls = prediction.get("urls") or {}
        poll_url = urls.get("get")
        if not poll_url:
            raise RuntimeError("prediction has no status URL")
        prediction = api_json("GET", poll_url, token, timeout=60)
    status = prediction.get("status")
    log(f"status: {status}")
    if status != "succeeded":
        raise RuntimeError(f"prediction {status}: {prediction.get('error') or 'no error message'}")
    urls = output_urls(prediction.get("output"))
    if not urls:
        raise RuntimeError("prediction succeeded but returned no image")
    return urls


def download(url: str, token: str) -> bytes:
    def fetch(auth: bool) -> bytes:
        headers = {"User-Agent": USER_AGENT}
        if auth:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()

    try:
        return fetch(False)
    except urllib.error.HTTPError as exc:
        if exc.code not in (401, 403):
            raise RuntimeError(f"download failed ({exc.code})") from exc
        return fetch(True)


def extension_from_url(url: str, fallback: str) -> str:
    suffix = Path(urllib.parse.urlparse(url).path).suffix.lower().lstrip(".")
    if suffix == "jpeg":
        return "jpg"
    if suffix in {"png", "jpg", "webp", "gif"}:
        return suffix
    return fallback


def slug(prompt: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")
    return text[:40] or "image"


def destination(requested: str, prompt: str, extension: str, index: int, count: int) -> Path:
    if requested:
        path = Path(requested).expanduser()
        if count > 1:
            suffix = path.suffix or f".{extension}"
            path = path.with_name(f"{path.stem}-{index}{suffix}")
        return path
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = f"{stamp}-{slug(prompt)}"
    if count > 1:
        name += f"-{index}"
    return Path("out/replicate") / f"{name}.{extension}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prompt_pos", nargs="?", help="prompt text (same as --prompt)")
    parser.add_argument("--prompt", help="prompt text")
    parser.add_argument("--image", "-i", action="append", default=[], help="input image path or URL; repeat to send several")
    parser.add_argument("--output", "-o", default="", help="file to write (default: out/replicate/<time>-<prompt>.png)")
    parser.add_argument("--model", "-m", default=DEFAULT_MODEL, help=f"owner/name on Replicate (default: {DEFAULT_MODEL})")
    parser.add_argument("--aspect-ratio", default="1:1", help="frame shape, when the model has that input (default: 1:1)")
    parser.add_argument("--format", dest="output_format", default="png", help="png, jpg, or webp (default: png)")
    parser.add_argument("--resolution", default="", help="1K, 2K, or 4K on models that accept it")
    parser.add_argument("--seed", type=int, default=None, help="optional seed, when the model accepts one")
    parser.add_argument("--timeout", type=int, default=600, help="seconds to wait for the prediction (default: 600)")
    parser.add_argument("--dry-run", action="store_true", help="check the model and print the inputs, then stop")
    return parser.parse_args()


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:
        pass
    args = parse_args()
    prompt = (args.prompt or args.prompt_pos or "").strip()
    if not prompt:
        sys.exit("a prompt is required. Pass it as the first argument or as --prompt.")
    if args.model.count("/") != 1 or args.model.startswith("/") or args.model.endswith("/"):
        sys.exit("model must look like owner/name, for example google/nano-banana")

    load_env()
    token = need_token()
    log(f"model: {args.model}")
    props = input_schema(args.model, token)
    payload = build_input(args, props, prompt)
    log("input: " + json.dumps(redact(payload), ensure_ascii=False))
    if args.dry_run:
        log("dry run: nothing sent")
        return

    log("requesting image...")
    deadline = time.time() + max(30, args.timeout)
    urls = generate(args.model, token, payload, deadline)
    written = []
    for index, url in enumerate(urls, start=1):
        extension = extension_from_url(url, args.output_format or "png")
        path = destination(args.output, prompt, extension, index, len(urls))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(download(url, token))
        log(f"saved: {path}")
        written.append(path)
    for path in written:
        print(path, flush=True)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except urllib.error.URLError as exc:
        sys.exit(f"network error: {exc.reason}")
    except KeyboardInterrupt:
        sys.exit("cancelled")

"""YAML tool catalog, choice resolution, and CLI command building."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from pywocky.paths import REPO_ROOT, TOOLS_DIR, unified_python


class CommandError(Exception):
    """Raised when a tool form is missing required input or script paths."""


def _normalize_category(raw: str) -> str:
    """Strip leading emoji/symbols so categories from YAML match auto-detected ones."""
    cleaned = re.sub(r"^[^\w]+", "", raw).strip()
    return cleaned or "General Tools"


def detect_category_and_icon(tool: dict[str, Any]) -> tuple[str, str]:
    if "category" in tool:
        return _normalize_category(str(tool["category"])), str(tool.get("icon", "•"))

    tid = str(tool.get("id", "")).lower()
    name = str(tool.get("name", "")).lower()

    if any(k in tid or k in name for k in ("png", "webp", "img", "thumb", "image", "pixel")):
        return "Image Processing", str(tool.get("icon", "•"))
    if any(k in tid or k in name for k in ("vid", "gif", "loop", "media_optimize", "retro_toolkit", "cartoon", "glitch")):
        return "Video & Animation", str(tool.get("icon", "•"))
    if any(k in tid or k in name for k in ("tts", "blendr", "voice", "audio")):
        return "Audio & Speech", str(tool.get("icon", "•"))
    if any(k in tid or k in name for k in ("code", "s3", "clean", "rename", "snapshot", "youtube")):
        return "Utilities & Web", str(tool.get("icon", "•"))
    return "General Tools", str(tool.get("icon", "•"))


def load_tool_configs(*, include_interactive: bool = False) -> list[dict[str, Any]]:
    """Load YAML tool definitions from pywocky/tools/."""
    configs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if not TOOLS_DIR.exists():
        return configs

    for file in sorted(TOOLS_DIR.glob("*.yaml")):
        with open(file, "r", encoding="utf-8") as handle:
            tool = yaml.safe_load(handle)
        if not tool or "id" not in tool:
            continue
        if not include_interactive and tool.get("interactive", False):
            continue

        tool_id = str(tool["id"])
        if tool_id in seen_ids:
            continue
        seen_ids.add(tool_id)

        cat, icon = detect_category_and_icon(tool)
        tool["category"] = cat
        tool["icon"] = icon
        configs.append(tool)

    return configs


def resolve_choice_options(choices_def: Any) -> list[tuple[str, str]]:
    """Resolve static lists, label/value pairs, or glob patterns for Select fields."""
    if isinstance(choices_def, list):
        options: list[tuple[str, str]] = []
        for item in choices_def:
            if isinstance(item, dict):
                label = str(item.get("label", item.get("value", "")))
                value = str(item.get("value", ""))
                options.append((label, value))
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                options.append((str(item[0]), str(item[1])))
            else:
                options.append((str(item), str(item)))
        return options

    if isinstance(choices_def, str):
        pattern_str = choices_def.strip()
        match = re.search(r"[<{](.*?)[>}]", pattern_str)
        extensions: list[str] = []
        if match:
            extensions = [e.strip().lower() for e in match.group(1).split(",")]
            base_pattern = pattern_str[: match.start()] + "*" + pattern_str[match.end() :]
        else:
            base_pattern = pattern_str

        clean_path = Path(base_pattern)
        full_pattern_path = REPO_ROOT / clean_path if not clean_path.is_absolute() else clean_path
        dir_path = full_pattern_path.parent
        file_glob = full_pattern_path.name

        options = []
        if dir_path.exists() and dir_path.is_dir():
            matched_files = list(dir_path.glob(file_glob))
            if extensions:
                valid_exts = {f".{e.lstrip('.')}" for e in extensions}
                matched_files = [f for f in matched_files if f.suffix.lower() in valid_exts]
            for f in sorted(matched_files, key=lambda x: x.name.lower()):
                options.append((f.name, str(f.absolute())))
        return options

    return []


def resolve_execution_command(tool_config: dict[str, Any]) -> list[str]:
    """Resolve the base executable command, preferring the single unified .venv."""
    script_path = (REPO_ROOT / tool_config["script_path"]).resolve()
    if not script_path.exists():
        raise CommandError(f"Script not found: {script_path}")

    if script_path.suffix == ".py":
        # Explicit venv_path (if still present on disk)
        if "venv_path" in tool_config:
            venv_dir = REPO_ROOT / tool_config["venv_path"]
            for binary in ("python", "python3"):
                candidate = venv_dir / "bin" / binary
                if candidate.exists():
                    return [str(candidate), str(script_path)]

        # Special-case isolated heavy ML venvs (e.g. pyviddy TensorFlow) if present
        if "pyviddy" in script_path.parts:
            for venv_name in (".venv", "venv"):
                for binary in ("python", "python3"):
                    candidate = script_path.parent / venv_name / "bin" / binary
                    if candidate.exists():
                        return [str(candidate), str(script_path)]

        # Default: use PyWocky's single unified .venv
        return [unified_python(), str(script_path)]

    if script_path.suffix == ".sh":
        return ["bash", str(script_path)]

    raise CommandError(f"Unsupported script type: {script_path.suffix}")


def append_cli_value(cmd_args: list[str], flag: str, value: str) -> None:
    """Append a flag/value pair or positional value to cmd_args."""
    flag = flag.strip()
    if flag.startswith("-"):
        cmd_args.extend([flag, value])
    else:
        cmd_args.append(value)


def arg_key(arg: dict[str, Any], index: int) -> str:
    """Stable identifier for an argument inside a tool form."""
    clean_flag = str(arg.get("flag", "")).lstrip("-").replace("-", "_")
    if clean_flag:
        return f"{clean_flag}__{arg['type']}"
    return f"pos{index}__{arg['type']}"


def build_tool_command(tool: dict[str, Any], values: dict[str, Any]) -> list[str]:
    """Build the full argv list for a YAML tool from its current form values."""
    base_cmd = resolve_execution_command(tool)
    cmd_args: list[str] = []

    for idx, arg in enumerate(tool.get("arguments", [])):
        key = arg_key(arg, idx)
        kind = arg["type"]
        flag = str(arg.get("flag", ""))
        # Omitted keys = hidden via show_when (or intentionally skipped); use script defaults.
        if key not in values:
            continue
        val = values.get(key)

        if kind in ("text", "file", "integer"):
            text_val = str(val or "").strip()
            if text_val:
                append_cli_value(cmd_args, flag, text_val)
            elif arg.get("required"):
                raise CommandError(f"Missing required field: {arg['name']}")
        elif kind == "slider":
            text_val = str(val if val is not None else arg.get("default", 1)).strip()
            if text_val:
                append_cli_value(cmd_args, flag, text_val)
        elif kind == "choice":
            text_val = str(val or "").strip()
            if text_val:
                append_cli_value(cmd_args, flag, text_val)
            elif arg.get("required"):
                raise CommandError(f"Missing required choice: {arg['name']}")
        elif kind == "boolean":
            if bool(val) and flag:
                cmd_args.append(flag)

    return base_cmd + cmd_args

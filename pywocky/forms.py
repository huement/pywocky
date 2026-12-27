"""Dynamic forms built from YAML tool specs (Bare Bones Studio style)."""

from __future__ import annotations

from typing import Any

from textual.app import ComposeResult
from textual.containers import ScrollableContainer, Vertical
from textual.widget import Widget
from textual.widgets import Button, Checkbox, Input, Label, Select, Static

from pywocky.catalog import arg_key, resolve_choice_options

try:
    from textual_slider import Slider
except ImportError:
    Slider = None


def form_widget_id(tool_id: str, key: str) -> str:
    return f"cfg__{tool_id}__{key}"


def field_wrap_id(tool_id: str, key: str) -> str:
    return f"field__{tool_id}__{key}"


class DynamicToolForm(Widget):
    """One PyWocky YAML tool: scrollable inputs and a Generate/Run button."""

    def __init__(self, tool_config: dict[str, Any], **kwargs) -> None:
        super().__init__(id=tool_config["id"], **kwargs)
        self.config = tool_config

    def compose(self) -> ComposeResult:
        yield Label(self.config["name"], classes="form-title")
        desc = self.config.get("description", "")
        if desc:
            yield Static(desc, classes="hint")

        with ScrollableContainer(classes="form-fields"):
            for idx, arg in enumerate(self.config.get("arguments", [])):
                key = arg_key(arg, idx)
                wid = form_widget_id(self.config["id"], key)
                wrap_id = field_wrap_id(self.config["id"], key)
                kind = arg["type"]

                with Vertical(id=wrap_id, classes="form-field"):
                    if kind != "boolean":
                        req = " *" if arg.get("required") else ""
                        yield Label(f"{arg['name']}{req}")
                    if arg.get("description") and kind != "boolean":
                        yield Static(str(arg["description"]), classes="hint")

                    if kind in ("text", "file", "integer"):
                        yield Input(
                            value=str(arg.get("default", "")),
                            placeholder=str(arg.get("placeholder", "")),
                            id=wid,
                        )
                    elif kind == "slider":
                        min_val = int(arg.get("min", 1))
                        max_val = int(arg.get("max", 100))
                        default_val = int(arg.get("default", min_val))
                        if Slider is not None:
                            try:
                                yield Slider(
                                    min=min_val,
                                    max=max_val,
                                    value=default_val,
                                    id=wid,
                                )
                            except Exception:
                                yield Input(
                                    value=str(default_val),
                                    placeholder=f"Range {min_val}-{max_val}",
                                    id=wid,
                                )
                        else:
                            yield Input(
                                value=str(default_val),
                                placeholder=f"Range {min_val}-{max_val}",
                                id=wid,
                            )
                    elif kind == "boolean":
                        label_text = arg.get("description") or arg["name"]
                        yield Checkbox(
                            str(label_text),
                            value=bool(arg.get("default", False)),
                            id=wid,
                        )
                    elif kind == "choice":
                        options = resolve_choice_options(arg.get("choices", []))
                        if not arg.get("required", False) and not any(v == "" for _, v in options):
                            options.insert(0, ("-- None (Disabled) --", ""))

                        default_val = str(arg.get("default", ""))
                        valid_values = [v for _, v in options]
                        if default_val in valid_values:
                            init_val = default_val
                        elif options:
                            init_val = options[0][1]
                        else:
                            init_val = Select.BLANK

                        yield Select(
                            options=[(label, val) for label, val in options],
                            value=init_val,
                            allow_blank=not bool(arg.get("required", False)),
                            id=wid,
                        )

        yield Button(
            f"RUN {self.config['name'].upper()}",
            id=f"run__{self.config['id']}",
            classes="generate-btn",
        )

    def on_mount(self) -> None:
        self._apply_show_when()

    def on_select_changed(self, event: Select.Changed) -> None:
        if str(event.select.id or "").startswith(f"cfg__{self.config['id']}__"):
            self._apply_show_when()

    def _current_values_by_name(self) -> dict[str, str]:
        """Map argument display names → current string values (best-effort)."""
        by_name: dict[str, str] = {}
        for idx, arg in enumerate(self.config.get("arguments", [])):
            key = arg_key(arg, idx)
            wid = f"#{form_widget_id(self.config['id'], key)}"
            try:
                control = self.query_one(wid)
            except Exception:
                continue
            kind = arg["type"]
            if kind == "boolean":
                by_name[arg["name"]] = "true" if bool(control.value) else "false"
            elif kind == "choice":
                val = control.value
                by_name[arg["name"]] = (
                    "" if val is Select.BLANK or val is None else str(val)
                )
            elif kind == "slider":
                by_name[arg["name"]] = str(
                    getattr(control, "value", arg.get("default", 1))
                )
            else:
                by_name[arg["name"]] = str(control.value).strip()
        return by_name

    def _field_is_visible(self, arg: dict[str, Any], values_by_name: dict[str, str]) -> bool:
        show_when = arg.get("show_when")
        if not show_when:
            return True
        controller = str(show_when.get("argument") or show_when.get("name") or "")
        if not controller:
            return True
        current = values_by_name.get(controller, "")
        allowed = show_when.get("in")
        if allowed is not None:
            return current in {str(v) for v in allowed}
        equals = show_when.get("eq")
        if equals is not None:
            return current == str(equals)
        return True

    def _apply_show_when(self) -> None:
        values_by_name = self._current_values_by_name()
        for idx, arg in enumerate(self.config.get("arguments", [])):
            if not arg.get("show_when"):
                continue
            key = arg_key(arg, idx)
            wrap_id = f"#{field_wrap_id(self.config['id'], key)}"
            try:
                wrap = self.query_one(wrap_id)
            except Exception:
                continue
            wrap.display = self._field_is_visible(arg, values_by_name)

    def values(self) -> dict[str, Any]:
        """Collect current widget values keyed by arg_key()."""
        collected: dict[str, Any] = {}
        values_by_name = self._current_values_by_name()
        for idx, arg in enumerate(self.config.get("arguments", [])):
            if not self._field_is_visible(arg, values_by_name):
                continue
            key = arg_key(arg, idx)
            wid = f"#{form_widget_id(self.config['id'], key)}"
            control = self.query_one(wid)
            kind = arg["type"]

            if kind == "boolean":
                collected[key] = bool(control.value)
            elif kind == "choice":
                val = control.value
                collected[key] = "" if val is Select.BLANK or val is None else str(val)
            elif kind == "slider":
                collected[key] = str(getattr(control, "value", arg.get("default", 1)))
            else:
                collected[key] = str(control.value).strip()
        return collected

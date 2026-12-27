"""PyWocky YAML media tools pane."""

from __future__ import annotations

from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import ContentSwitcher, OptionList
from textual.widgets.option_list import Option

from pywocky.forms import DynamicToolForm


class ToolsPane(Horizontal):
    """Categorized tool list on the left, live dynamic form on the right."""

    def __init__(self, tools: list[dict[str, Any]], **kwargs) -> None:
        super().__init__(**kwargs)
        self.tools = tools
        self.by_id: dict[str, dict[str, Any]] = {t["id"]: t for t in tools}
        self.current: str = tools[0]["id"] if tools else ""

    def _build_options(self) -> list[Option]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for tool in self.tools:
            grouped.setdefault(tool["category"], []).append(tool)

        options: list[Option] = []
        for cat_name in sorted(grouped.keys()):
            options.append(Option(f"── {cat_name.upper()} ──", disabled=True))
            for tool in sorted(grouped[cat_name], key=lambda x: str(x["name"]).lower()):
                options.append(Option(f"  {tool['name']}", id=tool["id"]))
        return options

    def compose(self) -> ComposeResult:
        yield OptionList(*self._build_options(), id="tools-list")
        with ContentSwitcher(initial=self.current or None, id="tools-switch"):
            for tool in self.tools:
                yield DynamicToolForm(tool)

    def on_mount(self) -> None:
        if not self.current:
            return
        listing = self.query_one("#tools-list", OptionList)
        for index, option in enumerate(listing.options):
            if option.id == self.current:
                listing.highlighted = index
                break

    def _select_tool(self, tool_id: str | None) -> None:
        if not tool_id or tool_id not in self.by_id:
            return
        self.current = tool_id
        self.query_one("#tools-switch", ContentSwitcher).current = tool_id

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_list.id == "tools-list":
            self._select_tool(event.option_id)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id == "tools-list":
            self._select_tool(event.option_id)

    def active_form(self) -> DynamicToolForm | None:
        if not self.current:
            return None
        try:
            return self.query_one(f"#{self.current}", DynamicToolForm)
        except Exception:
            return None

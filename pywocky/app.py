"""PyWocky — unified Studio-style tabbed TUI for Media Tools, Spear of A-Log, and TTS Blendr."""

from __future__ import annotations

import shlex

from textual import work
from textual.app import App, ComposeResult
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    OptionList,
    Select,
    Static,
    TabbedContent,
    TabPane,
)
from textual_window import WindowBar

from pywocky import __version__
from pywocky.catalog import CommandError, build_tool_command, load_tool_configs
from pywocky.panes.home import HomePane
from pywocky.panes.outputs import OutputsPane
from pywocky.panes.spear import SpearPane
from pywocky.panes.tools import ToolsPane
from pywocky.panes.tts import TTSPane
from pywocky.paths import REPO_ROOT
from pywocky.runner import LogWindow, stream_command


class PyWockyApp(App):
    """Unified AV orchestrator with Home, Media Tools, Spear of A-Log, TTS Blendr, and Outputs."""

    TITLE = f"PyWocky v{__version__}"
    CSS = """
    Screen {
        background: black;
        color: white;
    }

    Header {
        background: black;
        color: white;
        border-bottom: double white;
    }

    Footer {
        background: black;
        color: white;
    }

    /* Top-level Tabs (StudioApp style) */
    #main-tabs {
        height: 1fr;
    }
    #main-tabs > ContentSwitcher {
        height: 1fr;
    }
    TabPane {
        height: 1fr;
        padding: 0;
    }
    Tabs {
        background: black;
    }
    Tab {
        background: black;
        color: #cccccc;
    }
    Tab.-active {
        color: #00e5ff;
        text-style: bold;
    }
    Underline > .underline--bar {
        color: #00e5ff;
    }

    /* Shared form typography & controls */
    Label {
        margin-top: 1;
        text-style: bold;
        color: white;
    }
    Input, Select {
        margin-bottom: 1;
    }
    Checkbox {
        margin-bottom: 1;
    }
    Slider {
        width: 1fr;
        margin-bottom: 1;
    }
    .hint {
        color: #9aa4ad;
        text-style: italic;
        height: auto;
    }
    .form-title {
        color: #00e5ff;
        text-style: bold;
        margin-top: 0;
    }
    .form-fields {
        height: 1fr;
    }
    Button.generate-btn {
        width: 100%;
        margin-top: 1;
        background: #00e5ff;
        color: black;
        text-style: bold;
        border: block #00e5ff;
    }
    Button.generate-btn:hover {
        background: #5ff2ff;
    }

    /* Home / Title Screen */
    TabPane#home {
        align: center middle;
        background: black;
    }
    #home-pane {
        width: 100%;
        height: 100%;
        align: center middle;
        background: black;
    }
    #home-center {
        width: 100%;
        height: auto;
        align: center middle;
        background: black;
    }
    #home-logo {
        width: 100%;
        height: auto;
        background: black;
        content-align: center middle;
    }
    #home-tagline {
        width: 100%;
        height: 1;
        margin-top: 1;
        color: #ffcf33;
        text-style: bold;
        content-align: center middle;
    }
    #home-version {
        width: 100%;
        height: 1;
        margin-top: 1;
        color: #00e5ff;
        text-style: bold;
        content-align: center middle;
    }
    #home-status {
        width: 100%;
        height: 1;
        margin-top: 1;
        color: #cccccc;
        content-align: center middle;
    }
    #home-nav {
        width: 100%;
        height: auto;
        margin-top: 2;
        align: center middle;
    }
    .home-btn {
        width: auto;
        min-width: 18;
        margin: 0 1;
        background: #111820;
        color: white;
        border: solid #00e5ff;
    }
    .home-btn:hover {
        background: #00e5ff;
        color: black;
    }
    .home-btn.spear-accent {
        border: solid #00ff66;
    }
    .home-btn.spear-accent:hover {
        background: #00ff66;
        color: black;
    }
    .home-btn.tts-accent {
        border: solid #f42557;
    }
    .home-btn.tts-accent:hover {
        background: #f42557;
        color: white;
    }

    /* Media Tools Tab */
    #tools-pane {
        height: 1fr;
    }
    #tools-list {
        width: 30%;
        height: 100%;
        background: black;
        border-right: solid white;
        padding: 0;
    }
    #tools-list:focus {
        border-right: solid #00e5ff;
    }
    #tools-list > .option-list--option-disabled {
        color: #00e5ff;
        text-style: bold;
        background: #0d1b24;
        opacity: 100%;
    }
    #tools-list > .option-list--option-highlighted {
        background: #00e5ff;
        color: black;
        text-style: bold;
    }
    #tools-switch {
        width: 70%;
        height: 100%;
        padding: 1 2;
    }
    DynamicToolForm {
        height: 100%;
    }
    #command-preview {
        height: 3;
        padding: 0 1;
        color: #00e5ff;
        background: #080c10;
        border-top: solid #2a343d;
        content-align: left middle;
    }

    /* Spear of A-Log Tab */
    #spear-pane {
        height: 1fr;
        padding: 0 1;
    }
    #spear-header {
        height: 3;
        align: left middle;
        border-bottom: solid #00ff66;
        margin-bottom: 1;
    }
    #spear-title {
        width: auto;
        margin-right: 2;
        color: #00ff66;
        text-style: bold;
        content-align: left middle;
    }
    .spear-inline-label {
        width: auto;
        margin: 0 1;
        color: #00ff66;
        content-align: left middle;
    }
    #spear-out-dir {
        width: 1fr;
        margin: 0;
    }
    #spear-body {
        height: 1fr;
    }
    #spear-left {
        width: 60%;
        height: 100%;
        padding-right: 1;
        border-right: solid #2a343d;
    }
    #spear-right {
        width: 40%;
        height: 100%;
        padding-left: 1;
    }
    #spear-subtabs {
        height: 1fr;
    }
    #spear-subtabs > ContentSwitcher {
        height: 1fr;
    }
    #spear-subtabs Tab.-active {
        color: #00ff66;
    }
    #spear-subtabs Underline > .underline--bar {
        color: #00ff66;
    }
    .spear-form {
        height: 1fr;
        padding: 0 1;
    }
    .spear-label {
        margin-top: 1;
        color: #00ff66;
        text-style: bold;
    }
    .time-row {
        height: 3;
        margin-bottom: 1;
    }
    .time-input {
        width: 1fr;
        margin-right: 1;
    }
    .spear-opt-row {
        height: 3;
        align: left middle;
        margin-top: 1;
    }
    .spear-col-label {
        width: 12;
        margin: 0 1 0 0;
        color: #00ff66;
        content-align: left middle;
    }
    .spear-col-widget {
        width: 1fr;
        margin-right: 1;
    }
    .spear-half {
        width: 1fr;
        height: 3;
        align: left middle;
    }
    .spear-half-label {
        width: auto;
        height: 3;
        margin: 0;
        padding: 1 1 0 0;
        color: #00ff66;
    }
    .spear-half-widget {
        width: 1fr;
        margin: 0 1 0 0;
    }
    #yt-auth-status {
        height: auto;
        margin: 0;
        color: $text-muted;
    }
    #spear-actions {
        height: 3;
        margin-top: 1;
    }
    .spear-go-btn {
        width: 2fr;
        margin-right: 1;
        background: #00ff66;
        color: black;
        text-style: bold;
        border: block #00ff66;
    }
    #spear-btn-cancel {
        width: 1fr;
    }
    #spear-pbar {
        margin-top: 1;
    }
    #spear-pbar .bar--complete {
        color: #00ff66;
    }
    #spear-status, #spear-eta {
        height: auto;
        margin-top: 1;
        color: white;
    }
    #spear-log {
        height: 1fr;
        margin-top: 1;
        border: solid #00ff66;
        background: black;
    }

    /* TTS Blendr Tab */
    #tts-pane {
        height: 1fr;
        padding: 1;
    }
    #tts-left {
        width: 55%;
        height: 100%;
        padding-right: 2;
        border-right: solid #2a343d;
    }
    #tts-right {
        width: 45%;
        height: 100%;
        padding-left: 2;
    }
    .tts-section-title {
        color: #f42557;
        text-style: bold;
        margin-top: 0;
        margin-bottom: 1;
    }
    #tts-file-bar {
        height: 3;
        margin-bottom: 1;
        align: left middle;
    }
    #tts-file-display {
        width: 1fr;
        height: 3;
        padding: 0 1;
        border: solid #2a343d;
        content-align: left middle;
        color: #cccccc;
    }
    #tts-file-bar Button {
        width: auto;
        min-width: 10;
        margin-left: 1;
    }
    #tts-text-area {
        height: 1fr;
        border: solid #00e5ff;
        background: #080c10;
    }
    #tts-mode {
        height: auto;
        margin-bottom: 1;
        background: #080c10;
        border: solid #2a343d;
    }
    #tts-voice-2-wrap {
        height: auto;
    }
    #tts-actions {
        height: 3;
        margin-top: 1;
    }
    #tts-generate-btn {
        width: 2fr;
        margin-top: 0;
        margin-right: 1;
    }
    #tts-open-btn {
        width: 1fr;
    }

    /* FilePickerModal from voiceblend_tui */
    FileSelectionModal {
        align: center middle;
    }
    FileSelectionModal > Vertical {
        width: 80;
        height: 30;
        background: black;
        border: heavy #00e5ff;
        padding: 1 2;
    }
    FileSelectionModal #file-tree {
        height: 1fr;
        border: solid #2a343d;
        margin: 1 0;
    }
    FileSelectionModal Horizontal {
        height: 3;
        align: right middle;
    }
    FileSelectionModal Button {
        margin-left: 1;
    }

    /* Outputs Tab */
    #outputs-pane {
        height: 1fr;
        padding: 0 1;
    }
    #outputs-bar {
        height: 3;
        margin-bottom: 1;
        align: left middle;
    }
    .dir-btn {
        width: auto;
        margin-right: 1;
    }
    #outputs-body {
        height: 1fr;
    }
    #outputs-tree {
        width: 45%;
        height: 100%;
        border-right: solid white;
        background: black;
    }
    #file-pane {
        width: 55%;
        height: 100%;
        padding: 0 2;
    }
    #file-info {
        height: 1fr;
        margin-top: 1;
        color: #cccccc;
    }
    #file-actions {
        height: 3;
        margin-top: 1;
    }
    #file-actions Button {
        margin-right: 1;
    }
    """

    BINDINGS = [
        ("1", "tab('home')", "Home"),
        ("2", "tab('tools')", "Tools"),
        ("3", "tab('spear')", "Spear"),
        ("4", "tab('tts')", "TTS"),
        ("5", "tab('outputs')", "Outputs"),
        ("g", "run_active", "Run"),
        ("c", "toggle_console", "Console"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.tools = load_tool_configs(include_interactive=False)
        self._busy = False

    def compose(self) -> ComposeResult:
        # WindowBar has to be composed before Header and Footer, or it covers them.
        yield WindowBar(start_open=True)
        yield Header(show_clock=True)
        with TabbedContent(initial="home", id="main-tabs"):
            with TabPane("Home", id="home"):
                yield HomePane(id="home-pane")
            with TabPane("Media Tools", id="tools"):
                yield ToolsPane(self.tools, id="tools-pane")
            with TabPane("Spear of A-Log", id="spear"):
                yield SpearPane(id="spear-pane")
            with TabPane("TTS Blendr", id="tts"):
                yield TTSPane(id="tts-pane")
            with TabPane("Outputs", id="outputs"):
                yield OutputsPane(id="outputs-pane")
        yield Static("", id="command-preview")
        yield LogWindow()
        yield Footer()

    def on_mount(self) -> None:
        self.refresh_command_preview()

    def action_tab(self, tab_id: str) -> None:
        self.query_one("#main-tabs", TabbedContent).active = tab_id
        self.refresh_command_preview()

    def action_toggle_console(self) -> None:
        win = self.query_one(LogWindow)
        win.open_state = not win.open_state

    def action_run_active(self) -> None:
        active = self.query_one("#main-tabs", TabbedContent).active
        if active == "tools":
            tool_id = self.query_one("#tools-pane", ToolsPane).current
            if tool_id:
                self.run_yaml_tool(tool_id)
        elif active == "spear":
            self.query_one("#spear-pane", SpearPane).trigger_start()
        elif active == "tts":
            self.query_one("#tts-pane", TTSPane).trigger_generate()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""
        if bid.startswith("nav__"):
            self.action_tab(bid.removeprefix("nav__"))
        elif bid.startswith("run__"):
            self.run_yaml_tool(bid.removeprefix("run__"))

    def on_input_changed(self, _event: Input.Changed) -> None:
        self.refresh_command_preview()

    def on_select_changed(self, _event: Select.Changed) -> None:
        self.refresh_command_preview()

    def on_checkbox_changed(self, _event: Checkbox.Changed) -> None:
        self.refresh_command_preview()

    def on_option_list_option_highlighted(self, _event: OptionList.OptionHighlighted) -> None:
        self.refresh_command_preview()

    def on_option_list_option_selected(self, _event: OptionList.OptionSelected) -> None:
        self.refresh_command_preview()

    def on_tabbed_content_tab_activated(self, event: TabbedContent.TabActivated) -> None:
        if event.tabbed_content.id == "main-tabs":
            self.refresh_command_preview()

    def refresh_command_preview(self) -> None:
        try:
            preview = self.query_one("#command-preview", Static)
            active = self.query_one("#main-tabs", TabbedContent).active
        except Exception:
            return

        if active != "tools":
            preview.display = False
            return

        preview.display = True
        tools_pane = self.query_one("#tools-pane", ToolsPane)
        form = tools_pane.active_form()
        if form is None:
            preview.update("")
            return

        tool = tools_pane.by_id[tools_pane.current]
        try:
            cmd = build_tool_command(tool, form.values())
            preview.update(f"$ {shlex.join(cmd)}")
        except CommandError as exc:
            preview.update(f"[yellow]{exc}[/yellow]")
        except Exception:
            preview.update("")

    def reveal_console(self) -> None:
        self.query_one(LogWindow).open_state = True

    def log_plain(self, line: str) -> None:
        self.query_one(LogWindow).write_plain(line)

    def log_markup(self, markup: str) -> None:
        self.query_one(LogWindow).write_markup(markup)

    def run_yaml_tool(self, tool_id: str) -> None:
        tools_pane = self.query_one("#tools-pane", ToolsPane)
        tool = tools_pane.by_id.get(tool_id)
        if tool is None:
            return

        self.reveal_console()
        if self._busy:
            self.log_markup("[bold yellow]A tool is already running. Please wait.[/bold yellow]")
            return

        form = tools_pane.query_one(f"#{tool_id}")
        try:
            cmd = build_tool_command(tool, form.values())
        except CommandError as exc:
            self.log_markup(f"[bold red]Validation error:[/] {exc}")
            return

        self._busy = True
        self.query_one(LogWindow).clear_log()
        self.log_markup(f"[bold #00e5ff]Running:[/] {shlex.join(cmd)}\n")
        self._stream_yaml_tool(cmd)

    @work(thread=True)
    def _stream_yaml_tool(self, cmd: list[str]) -> None:
        def emit(line: str) -> None:
            self.call_from_thread(self.log_plain, line)

        try:
            code = stream_command(cmd, REPO_ROOT, emit)
            if code == 0:
                self.call_from_thread(
                    self.log_markup, "\n[bold #00ff66]✓ Execution completed successfully.[/]"
                )
            else:
                self.call_from_thread(
                    self.log_markup, f"\n[bold red]✗ Failed (exit code {code}).[/bold red]"
                )
        except Exception as exc:
            self.call_from_thread(self.log_markup, f"[bold red]Runtime error: {exc}[/bold red]")
        finally:
            self.call_from_thread(self._clear_busy)

    def _clear_busy(self) -> None:
        self._busy = False


# Keep backward-compatible alias in case anything imports OrchestratorApp.
OrchestratorApp = PyWockyApp


def main() -> None:
    PyWockyApp().run()


if __name__ == "__main__":
    main()

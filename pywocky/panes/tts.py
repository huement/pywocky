"""Embedded TTS Blendr tab pane using Kokoro ONNX in the shared venv."""

from __future__ import annotations

import subprocess
from pathlib import Path

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.widgets import Button, Input, Label, RadioSet, Select, Static, TextArea

from pywocky.paths import TTS_DIR, ensure_submodules_on_path

ensure_submodules_on_path()
from voiceblend_tui.core.blender import VoiceBlender  # noqa: E402
from voiceblend_tui.core.file_utils import FileUtils  # noqa: E402
from voiceblend_tui.core.settings import Settings  # noqa: E402
from voiceblend_tui.services.audio_service import AudioService  # noqa: E402
from voiceblend_tui.widgets.file_picker_modal import FileSelectionModal  # noqa: E402

RATIO_OPTIONS: list[tuple[str, str]] = [
    ("50 / 50 (Equal)", "0.5"),
    ("60 / 40", "0.4"),
    ("70 / 30", "0.3"),
    ("80 / 20", "0.2"),
    ("90 / 10", "0.1"),
    ("40 / 60", "0.6"),
    ("30 / 70", "0.7"),
    ("20 / 80", "0.8"),
    ("10 / 90", "0.9"),
]

FALLBACK_VOICES = [
    "af_bella",
    "af_sarah",
    "am_adam",
    "am_eric",
    "am_michael",
    "am_onyx",
    "bm_george",
]


class TTSPane(Horizontal):
    """Native Voice Blender workspace running Kokoro ONNX directly in-process."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.voices_dir = TTS_DIR / "voices"
        self.output_dir = TTS_DIR / "data"
        self.settings = Settings(env_file=TTS_DIR / ".env")
        self.blender = VoiceBlender(self.voices_dir)
        self.audio_service = AudioService(self.blender)

        self.selected_file: Path | None = None
        self.last_output: Path | None = None
        self.voice_mode: int = self.settings.get_int("voice_mode", 2)
        self.voice1: str | None = self.settings.get("voice1") or None
        self.voice2: str | None = self.settings.get("voice2") or None
        self.blend_ratio: float = self.settings.get_float("blend_ratio", 0.5)
        self._busy = False

    def compose(self) -> ComposeResult:
        with Vertical(id="tts-left"):
            yield Label("SCRIPT / TEXT INPUT", classes="tts-section-title")
            with Horizontal(id="tts-file-bar"):
                yield Static("No file loaded (type below)", id="tts-file-display")
                yield Button("Browse", id="tts-browse-btn", variant="primary")
                yield Button("Reload", id="tts-reload-btn", disabled=True)
                yield Button("Clear", id="tts-clear-btn")
            yield TextArea("", id="tts-text-area", language=None)
            yield Static("0 characters", id="tts-char-count", classes="hint")

        with Vertical(id="tts-right"):
            with ScrollableContainer(classes="form-fields"):
                yield Label("VOICE BLENDER (KOKORO ONNX)", classes="tts-section-title")
                yield Label("Mode")
                yield RadioSet("1 Voice", "2 Voices", id="tts-mode")

                yield Label("Voice 1")
                yield Select(
                    [(v, v) for v in FALLBACK_VOICES],
                    prompt="Loading voices...",
                    id="tts-voice-1",
                    allow_blank=True,
                )

                with Vertical(id="tts-voice-2-wrap"):
                    yield Label("Voice 2")
                    yield Select(
                        [(v, v) for v in FALLBACK_VOICES],
                        prompt="Loading voices...",
                        id="tts-voice-2",
                        allow_blank=True,
                    )
                    yield Label("Blend Ratio (Voice 1 / Voice 2)")
                    yield Select(
                        RATIO_OPTIONS,
                        value="0.5",
                        id="tts-ratio",
                        allow_blank=False,
                    )

                yield Label("Output Folder")
                yield Input(value=str(self.output_dir), id="tts-out-dir")

                yield Label("Output Filename (without .wav)")
                yield Input(value="output", placeholder="output", id="tts-out-name")
                yield Static("", id="tts-status", classes="hint")

            with Horizontal(id="tts-actions"):
                yield Button("GENERATE AUDIO", id="tts-generate-btn", classes="generate-btn")
                yield Button("Open WAV", id="tts-open-btn", disabled=True)

    def on_mount(self) -> None:
        radio = self.query_one("#tts-mode", RadioSet)
        if self.voice_mode == 1:
            radio._nodes[0].value = True
        else:
            radio._nodes[1].value = True
        self._sync_mode_visibility()
        self._load_voices_async()

    def _sync_mode_visibility(self) -> None:
        self.query_one("#tts-voice-2-wrap", Vertical).display = self.voice_mode == 2

    def _log(self, msg: str) -> None:
        if hasattr(self.app, "log_markup"):
            self.app.log_markup(msg)

    @work(thread=True)
    def _load_voices_async(self) -> None:
        voices = self.blender.list_models()
        if not voices:
            voices = list(FALLBACK_VOICES)
        self.app.call_from_thread(self._apply_loaded_voices, voices)

    def _apply_loaded_voices(self, voices: list[str]) -> None:
        options = [(v, v) for v in voices]
        v1 = self.query_one("#tts-voice-1", Select)
        v2 = self.query_one("#tts-voice-2", Select)
        v1.set_options(options)
        v2.set_options(options)

        if self.voice1 in voices:
            v1.value = self.voice1
        elif voices:
            v1.value = voices[0]
            self.voice1 = voices[0]

        if self.voice2 in voices:
            v2.value = self.voice2
        elif len(voices) > 1:
            v2.value = voices[1]
            self.voice2 = voices[1]

        ratio_str = f"{round(max(0.1, min(0.9, self.blend_ratio)), 1):.1f}"
        valid_ratios = {v for _, v in RATIO_OPTIONS}
        if ratio_str in valid_ratios:
            self.query_one("#tts-ratio", Select).value = ratio_str

        self.query_one("#tts-status", Static).update(
            f"[bold #00ff66]Ready[/] • {len(voices)} Kokoro voices loaded"
        )

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if event.text_area.id == "tts-text-area":
            count = len(event.text_area.text.strip())
            self.query_one("#tts-char-count", Static).update(f"{count} characters")

    def on_radio_set_changed(self, event: RadioSet.Changed) -> None:
        if event.radio_set.id != "tts-mode":
            return
        self.voice_mode = 1 if event.index == 0 else 2
        self.settings.set("voice_mode", str(self.voice_mode))
        self._sync_mode_visibility()
        self._update_smart_filename()

    def on_select_changed(self, event: Select.Changed) -> None:
        sid = event.select.id
        if sid == "tts-voice-1":
            self.voice1 = None if event.value is Select.BLANK else str(event.value)
            if self.voice1:
                self.settings.set("voice1", self.voice1)
            self._update_smart_filename()
        elif sid == "tts-voice-2":
            self.voice2 = None if event.value is Select.BLANK else str(event.value)
            if self.voice2:
                self.settings.set("voice2", self.voice2)
            self._update_smart_filename()
        elif sid == "tts-ratio" and event.value is not Select.BLANK:
            self.blend_ratio = float(event.value)
            self.settings.set("blend_ratio", str(self.blend_ratio))
            self._update_smart_filename()

    def _update_smart_filename(self) -> None:
        if self.selected_file is None:
            return
        base = self.selected_file.stem
        if self.voice_mode == 2 and self.voice1 and self.voice2:
            pct = int(round(self.blend_ratio * 100))
            name = f"{base}_{self.voice1}_{self.voice2}_{pct}"
        elif self.voice1:
            name = f"{base}_{self.voice1}"
        else:
            name = base
        self.query_one("#tts-out-name", Input).value = name

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "tts-browse-btn":
            event.stop()
            self.run_worker(self._browse_file(), exclusive=False)
        elif bid == "tts-reload-btn":
            event.stop()
            if self.selected_file and self.selected_file.exists():
                self._load_file(self.selected_file)
        elif bid == "tts-clear-btn":
            event.stop()
            self.selected_file = None
            self.query_one("#tts-file-display", Static).update("Type below or browse for a .txt script")
            self.query_one("#tts-text-area", TextArea).text = ""
            self.query_one("#tts-reload-btn", Button).disabled = True
        elif bid == "tts-generate-btn":
            event.stop()
            self.trigger_generate()
        elif bid == "tts-open-btn":
            event.stop()
            if self.last_output and self.last_output.exists():
                subprocess.Popen(["open", str(self.last_output)])

    async def _browse_file(self) -> None:
        start_dir = self.selected_file.parent if self.selected_file else TTS_DIR
        if not start_dir.exists():
            start_dir = Path.cwd()
        result = await self.app.push_screen_wait(FileSelectionModal(initial_path=start_dir))
        if result:
            self._load_file(Path(result))

    def _load_file(self, path: Path) -> None:
        try:
            content = FileUtils.read_text_file(path)
            self.selected_file = path
            self.query_one("#tts-file-display", Static).update(str(path))
            self.query_one("#tts-text-area", TextArea).text = content
            self.query_one("#tts-reload-btn", Button).disabled = False
            self._update_smart_filename()
            self._log(f"[bold #00e5ff]TTS:[/] Loaded {path.name} ({len(content)} chars)")
        except Exception as exc:
            self.app.notify(f"Could not read file: {exc}", severity="error")

    def trigger_generate(self) -> None:
        if self._busy:
            self.app.notify("Audio generation already in progress.", severity="warning")
            return

        text = self.query_one("#tts-text-area", TextArea).text.strip()
        if not text:
            self.app.notify("Enter text or load a .txt file first.", severity="warning")
            return
        if not self.voice1:
            self.app.notify("Select Voice 1 first.", severity="warning")
            return
        if self.voice_mode == 2 and not self.voice2:
            self.app.notify("Select Voice 2 first.", severity="warning")
            return

        out_dir_raw = self.query_one("#tts-out-dir", Input).value.strip()
        out_dir = Path(out_dir_raw).expanduser() if out_dir_raw else self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        stem = self.query_one("#tts-out-name", Input).value.strip() or "output"
        if stem.lower().endswith(".wav"):
            stem = stem[:-4]
        out_path = out_dir / f"{stem}.wav"

        self._busy = True
        self.query_one("#tts-generate-btn", Button).disabled = True
        self.query_one("#tts-status", Static).update(
            f"[bold yellow]Generating {out_path.name}...[/bold yellow]"
        )
        if hasattr(self.app, "reveal_console"):
            self.app.reveal_console()
        self._log(f"[bold #00e5ff]TTS:[/] Synthesizing {len(text)} chars -> {out_path}")
        self._run_synthesis(
            text=text,
            voice_mode=self.voice_mode,
            voice1=self.voice1,
            voice2=self.voice2,
            ratio=self.blend_ratio,
            out_path=out_path,
        )

    @work(thread=True)
    def _run_synthesis(
        self,
        text: str,
        voice_mode: int,
        voice1: str,
        voice2: str | None,
        ratio: float,
        out_path: Path,
    ) -> None:
        try:
            summary = self.audio_service.generate_audio(
                text=text,
                voice_mode=voice_mode,
                voice1=voice1,
                voice2=voice2,
                ratio=ratio,
                output_path=out_path,
            )
            self.app.call_from_thread(self._on_synthesis_done, out_path, summary, None)
        except Exception as exc:
            self.app.call_from_thread(self._on_synthesis_done, out_path, "", str(exc))

    def _on_synthesis_done(self, out_path: Path, summary: str, error: str | None) -> None:
        self._busy = False
        self.query_one("#tts-generate-btn", Button).disabled = False
        if error:
            self.query_one("#tts-status", Static).update(f"[bold red]Failed: {error}[/bold red]")
            self._log(f"[bold red]TTS Failed:[/] {error}")
            self.app.notify(f"TTS failed: {error}", severity="error")
            return

        self.last_output = out_path
        self.query_one("#tts-open-btn", Button).disabled = False
        self.query_one("#tts-status", Static).update(f"[bold #00ff66]✔ Saved {out_path.name}[/]")
        for line in summary.splitlines():
            self._log(f"[bold #00ff66]{line}[/]")
        self.app.notify(f"Saved {out_path.name}", severity="information")

"""Embedded Spear of A-Log tab pane (Kick & YouTube downloader + transcripts)."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
from pathlib import Path

from rich.markup import escape
from textual.app import ComposeResult
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.widgets import (
    Button,
    Checkbox,
    Input,
    Label,
    ProgressBar,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
)

from pywocky.paths import (
    DOWNLOADS_DIR,
    SPEAR_DIR,
    ensure_submodules_on_path,
    find_node_modules_dir,
    find_ytdlp,
)

ensure_submodules_on_path()
from spear_of_a_log import runtime as spear_runtime  # noqa: E402
from spear_of_a_log.auth import (  # noqa: E402
    NO_BROWSER,
    AuthResult,
    check_cookie_file,
    grab_browser_cookies,
)
from spear_of_a_log.youtube import (  # noqa: E402
    AUTH_HINT,
    YT_BROWSER_OPTIONS,
    download_and_filter_transcript,
    extract_video_id,
    looks_like_auth_error,
)

CACHE_FILE = SPEAR_DIR / "kick_downloader_cache.json"
GET_M3U8_SCRIPT = SPEAR_DIR / "src" / "spear_of_a_log" / "get_m3u8.js"


class SpearPane(Vertical):
    """Native Spear of A-Log workspace embedded inside PyWocky."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.download_process: asyncio.subprocess.Process | None = None
        self.cache: dict = self._load_cache()
        self._busy = False
        self._auth_ready = False

    def _load_cache(self) -> dict:
        if CACHE_FILE.exists():
            try:
                return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_cache(self) -> None:
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(self.cache, indent=2), encoding="utf-8")
        except Exception:
            pass

    def compose(self) -> ComposeResult:
        last_kick = str(self.cache.get("last_kick_url", ""))
        last_yt = str(self.cache.get("last_yt_url", ""))
        last_out_dir = str(self.cache.get("last_out_dir", str(DOWNLOADS_DIR)))
        cookies_browser = str(self.cache.get("yt_cookies_browser", "none"))
        if cookies_browser not in {opt[1] for opt in YT_BROWSER_OPTIONS}:
            cookies_browser = "none"
        cookies_file = str(self.cache.get("yt_cookies_file", ""))

        with Horizontal(id="spear-header"):
            yield Static("SPEAR OF A-LOG  •  Kick & YouTube Clipper + Transcripts", id="spear-title")
            yield Label("SAVE TO", classes="spear-inline-label")
            yield Input(value=last_out_dir, placeholder=str(DOWNLOADS_DIR), id="spear-out-dir")

        with Horizontal(id="spear-body"):
            with Vertical(id="spear-left"):
                with TabbedContent(initial="spear-tab-kick", id="spear-subtabs"):
                    with TabPane("KICK", id="spear-tab-kick"):
                        with ScrollableContainer(classes="spear-form"):
                            yield Label("Kick Video URL or VOD Path", classes="spear-label")
                            yield Input(
                                value=last_kick,
                                placeholder="channel/videos/01a026df-75b0-75e8-9e92-d9c1b5f7663f",
                                id="kick-url-input",
                            )
                            yield Label("Start Time (HH : MM : SS)", classes="spear-label")
                            with Horizontal(classes="time-row"):
                                yield Input(value="00", placeholder="HH", id="kick-start-h", classes="time-input", max_length=2)
                                yield Input(value="00", placeholder="MM", id="kick-start-m", classes="time-input", max_length=2)
                                yield Input(value="00", placeholder="SS", id="kick-start-s", classes="time-input", max_length=2)
                            yield Label("End Time (HH : MM : SS)", classes="spear-label")
                            with Horizontal(classes="time-row"):
                                yield Input(value="00", placeholder="HH", id="kick-end-h", classes="time-input", max_length=2)
                                yield Input(value="01", placeholder="MM", id="kick-end-m", classes="time-input", max_length=2)
                                yield Input(value="30", placeholder="SS", id="kick-end-s", classes="time-input", max_length=2)
                            yield Label("Output Filename (base name)", classes="spear-label")
                            yield Input(value="kick_clip", placeholder="kick_clip", id="kick-out-input")

                    with TabPane("YOUTUBE", id="spear-tab-yt"):
                        with ScrollableContainer(classes="spear-form"):
                            yield Label("YouTube Video URL", classes="spear-label")
                            yield Input(
                                value=last_yt,
                                placeholder="https://www.youtube.com/watch?v=...",
                                id="yt-url-input",
                            )
                            # Login: pick a browser (cookies grabbed for you) OR a cookies.txt
                            with Horizontal(classes="spear-opt-row"):
                                with Horizontal(classes="spear-half"):
                                    yield Label("Auth:", classes="spear-half-label")
                                    yield Select(
                                        options=YT_BROWSER_OPTIONS,
                                        value=cookies_browser,
                                        id="yt-cookies-browser",
                                        classes="spear-half-widget",
                                        allow_blank=False,
                                    )
                                with Horizontal(classes="spear-half"):
                                    yield Label("Cookies:", classes="spear-half-label")
                                    yield Input(
                                        value=cookies_file,
                                        placeholder="~/Downloads/cookies.txt",
                                        id="yt-cookies-file",
                                        classes="spear-half-widget",
                                    )
                            yield Static("Login: none (public videos only)", id="yt-auth-status")
                            with Horizontal(classes="spear-opt-row"):
                                yield Label("Recode:", classes="spear-col-label")
                                yield Checkbox("MP4", value=True, id="yt-recode-chk", classes="spear-col-widget")
                                yield Label("Max Res:", classes="spear-col-label")
                                yield Select(
                                    options=[
                                        ("1080p", "1080"),
                                        ("720p", "720"),
                                        ("480p", "480"),
                                        ("Best Available", "max"),
                                    ],
                                    value="720",
                                    id="yt-res-select",
                                    classes="spear-col-widget",
                                    allow_blank=False,
                                )
                            with Horizontal(classes="spear-opt-row"):
                                yield Label("Transcript:", classes="spear-col-label")
                                yield Checkbox("Include", value=False, id="yt-transcript-inc", classes="spear-col-widget")
                                yield Checkbox("No Video", value=False, id="yt-transcript-novideo", classes="spear-col-widget")
                            with Horizontal(classes="spear-opt-row"):
                                yield Label("Audio Only:", classes="spear-col-label")
                                yield Checkbox("Extract", value=False, id="yt-audio-only-chk", classes="spear-col-widget")
                                yield Select(
                                    options=[("MP3", "mp3"), ("WAV", "wav"), ("M4A", "m4a")],
                                    value="mp3",
                                    id="yt-audio-fmt",
                                    classes="spear-col-widget",
                                    allow_blank=False,
                                )
                            yield Label("Start Time (HH : MM : SS — blank for FULL video)", classes="spear-label")
                            with Horizontal(classes="time-row"):
                                yield Input(value="", placeholder="HH", id="yt-start-h", classes="time-input", max_length=2)
                                yield Input(value="", placeholder="MM", id="yt-start-m", classes="time-input", max_length=2)
                                yield Input(value="", placeholder="SS", id="yt-start-s", classes="time-input", max_length=2)
                            yield Label("End Time (HH : MM : SS — blank for FULL video)", classes="spear-label")
                            with Horizontal(classes="time-row"):
                                yield Input(value="", placeholder="HH", id="yt-end-h", classes="time-input", max_length=2)
                                yield Input(value="", placeholder="MM", id="yt-end-m", classes="time-input", max_length=2)
                                yield Input(value="", placeholder="SS", id="yt-end-s", classes="time-input", max_length=2)
                            yield Label("Output Filename (base name)", classes="spear-label")
                            yield Input(value="yt_clip", placeholder="yt_clip", id="yt-out-input")

                with Horizontal(id="spear-actions"):
                    yield Button("START DOWNLOAD", id="spear-btn-start", classes="spear-go-btn")
                    yield Button("CANCEL", id="spear-btn-cancel", variant="error", disabled=True)

            with Vertical(id="spear-right"):
                yield Label("DOWNLOAD MONITOR", classes="spear-label")
                yield ProgressBar(id="spear-pbar", total=100, show_percentage=True)
                yield Static("Status: Idle", id="spear-status")
                yield Static("Speed / ETA: --", id="spear-eta")
                yield RichLog(id="spear-log", markup=True, highlight=False)

    # ------------------------------------------------------------------ auth
    def on_mount(self) -> None:
        self._auth_ready = True
        self._show_auth_summary()

    def _set_auth_status(self, result: AuthResult | None, text: str = "") -> None:
        lbl = self.query_one("#yt-auth-status", Static)
        if result is None:
            lbl.update(text)
        elif not result.ok:
            lbl.update(f"[bold red]✘ {escape(result.message)}[/bold red]")
        elif not result.logged_in:
            lbl.update(f"[bold yellow]! {escape(result.message)}[/bold yellow]")
        else:
            lbl.update(f"[bold #00ff66]✔ {escape(result.message)}[/]")

    def _show_auth_summary(self) -> None:
        browser = str(self.query_one("#yt-cookies-browser", Select).value or NO_BROWSER)
        cookie_path = self.query_one("#yt-cookies-file", Input).value.strip()
        if browser != NO_BROWSER:
            self._set_auth_status(
                None, f"Login: {browser} cookies are grabbed fresh before each download.")
        elif cookie_path:
            self._set_auth_status(check_cookie_file(cookie_path))
        else:
            self._set_auth_status(None, "Login: none (public videos only)")

    async def _grab_cookies(self, browser: str) -> None:
        self._set_auth_status(
            None, f"[bold yellow]Grabbing cookies from {browser}... (click 'Always Allow' "
                  "if macOS asks for Keychain access)[/bold yellow]")
        result = await asyncio.to_thread(grab_browser_cookies, browser)
        self._set_auth_status(result)

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != "yt-cookies-browser" or not self._auth_ready:
            return
        event.stop()
        browser = str(event.value or NO_BROWSER)
        if self.cache.get("yt_cookies_browser") == browser and browser != NO_BROWSER:
            return  # value restored from cache at startup; don't prompt
        self.cache["yt_cookies_browser"] = browser
        self._save_cache()
        if browser == NO_BROWSER:
            self._show_auth_summary()
        else:
            self.run_worker(self._grab_cookies(browser), exclusive=True, group="spear-auth")

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "yt-cookies-file" or not self._auth_ready:
            return
        self.cache["yt_cookies_file"] = event.value.strip()
        self._save_cache()
        if str(self.query_one("#yt-cookies-browser", Select).value) == NO_BROWSER:
            self._show_auth_summary()

    async def _resolve_youtube_auth(self) -> tuple[bool, list[str]]:
        """Return (ok to continue?, yt-dlp cookie args)."""
        browser = str(self.query_one("#yt-cookies-browser", Select).value or NO_BROWSER)
        cookie_path = self.query_one("#yt-cookies-file", Input).value.strip()
        if browser != NO_BROWSER:
            self._log(f"[bold yellow]Grabbing fresh YouTube cookies from {browser}...[/bold yellow]")
            result = await asyncio.to_thread(grab_browser_cookies, browser)
        elif cookie_path:
            result = check_cookie_file(cookie_path)
        else:
            self._log("[dim]No login set: only public videos will work.[/dim]")
            return True, []
        self._set_auth_status(result)
        if not result.ok:
            self._log(f"[bold red]✘ {escape(result.message)}[/bold red]")
            return False, []
        color = "#00ff66" if result.logged_in else "yellow"
        self._log(f"[bold {color}]{'✔' if result.logged_in else '!'} {escape(result.message)}[/]")
        return True, ["--cookies", str(result.cookie_file)]

    def _log(self, markup: str) -> None:
        self.query_one("#spear-log", RichLog).write(markup)
        if hasattr(self.app, "log_markup"):
            self.app.log_markup(markup)

    def _set_running(self, running: bool) -> None:
        self._busy = running
        self.query_one("#spear-btn-start", Button).disabled = running
        self.query_one("#spear-btn-cancel", Button).disabled = not running

    def trigger_start(self) -> None:
        if self._busy:
            self.app.notify("A Spear download is already running.", severity="warning")
            return
        active = self.query_one("#spear-subtabs", TabbedContent).active
        source = "kick" if active == "spear-tab-kick" else "yt"
        self.run_worker(self._run_download(source), exclusive=True)

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "spear-btn-start":
            event.stop()
            self.trigger_start()
        elif event.button.id == "spear-btn-cancel":
            event.stop()
            if self.download_process is not None and self.download_process.returncode is None:
                self.download_process.terminate()
            self.query_one("#spear-status", Static).update("[bold red]Cancelled by user.[/bold red]")
            self._set_running(False)

    async def _run_download(self, source_tab: str) -> None:
        ytdlp_cmd = find_ytdlp()
        node_cmd = shutil.which("node")
        pbar = self.query_one("#spear-pbar", ProgressBar)
        lbl_status = self.query_one("#spear-status", Static)
        lbl_eta = self.query_one("#spear-eta", Static)
        log_widget = self.query_one("#spear-log", RichLog)
        log_widget.clear()
        pbar.progress = 0

        out_dir_raw = self.query_one("#spear-out-dir", Input).value.strip()
        out_dir = Path(out_dir_raw).expanduser() if out_dir_raw else DOWNLOADS_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        self.cache["last_out_dir"] = str(out_dir)

        if not ytdlp_cmd:
            self._log("[bold red]✘ yt-dlp not found in unified venv or PATH.[/bold red]")
            return

        # JS runtime + solver flags so YouTube's n/sig challenges get solved
        cmd = [ytdlp_cmd, "--newline", *spear_runtime.challenge_args()]
        is_full_video = False
        start_sec: int | None = None
        end_sec: int | None = None
        sh = sm = ss = eh = em = es = ""

        if source_tab == "kick":
            raw_url = self.query_one("#kick-url-input", Input).value.strip()
            if not raw_url:
                self._log("[bold red]✘ Enter a Kick URL or VOD path first.[/bold red]")
                return
            self.cache["last_kick_url"] = raw_url
            self._save_cache()

            url = raw_url if raw_url.startswith("http") else f"https://kick.com/{raw_url.lstrip('/')}"
            sh = (self.query_one("#kick-start-h", Input).value.strip() or "0").zfill(2)
            sm = (self.query_one("#kick-start-m", Input).value.strip() or "0").zfill(2)
            ss = (self.query_one("#kick-start-s", Input).value.strip() or "0").zfill(2)
            eh = (self.query_one("#kick-end-h", Input).value.strip() or "0").zfill(2)
            em = (self.query_one("#kick-end-m", Input).value.strip() or "0").zfill(2)
            es = (self.query_one("#kick-end-s", Input).value.strip() or "0").zfill(2)

            base_out = self.query_one("#kick-out-input", Input).value.strip() or "kick_clip"
            out_path = out_dir / f"{base_out}_{sh}_{sm}_{ss}__{eh}_{em}_{es}.mp4"
            start_sec = int(sh) * 3600 + int(sm) * 60 + int(ss)
            end_sec = int(eh) * 3600 + int(em) * 60 + int(es)
        else:
            url = self.query_one("#yt-url-input", Input).value.strip()
            if not url:
                self._log("[bold red]✘ Enter a YouTube URL first.[/bold red]")
                return
            cookies_browser = str(self.query_one("#yt-cookies-browser", Select).value or "none")
            cookies_file = self.query_one("#yt-cookies-file", Input).value.strip()
            self.cache["last_yt_url"] = url
            self.cache["yt_cookies_browser"] = cookies_browser
            self.cache["yt_cookies_file"] = cookies_file
            self._save_cache()

            auth_ok, auth_args = await self._resolve_youtube_auth()
            if not auth_ok:
                self._log("[bold red]Fix the Auth / Cookies settings and try again.[/bold red]")
                lbl_status.update("[bold red]Login setup failed.[/bold red]")
                return
            cmd.extend(auth_args)

            if self.query_one("#yt-recode-chk", Checkbox).value:
                cmd.extend(["--recode-video", "mp4"])

            res_val = self.query_one("#yt-res-select", Select).value
            if res_val and res_val != "max":
                cmd.extend(["-f", f"bv*[height<={res_val}]+ba/b[height<={res_val}]"])

            if self.query_one("#yt-audio-only-chk", Checkbox).value:
                audio_fmt = self.query_one("#yt-audio-fmt", Select).value or "mp3"
                cmd.extend(["-x", "--audio-format", str(audio_fmt)])

            sh = self.query_one("#yt-start-h", Input).value.strip()
            sm = self.query_one("#yt-start-m", Input).value.strip()
            ss = self.query_one("#yt-start-s", Input).value.strip()
            eh = self.query_one("#yt-end-h", Input).value.strip()
            em = self.query_one("#yt-end-m", Input).value.strip()
            es = self.query_one("#yt-end-s", Input).value.strip()

            base_out = self.query_one("#yt-out-input", Input).value.strip() or "yt_clip"
            if not any([sh, sm, ss, eh, em, es]):
                is_full_video = True
                out_path = out_dir / f"{base_out}_full.mp4"
            else:
                sh_f, sm_f, ss_f = (sh or "0").zfill(2), (sm or "0").zfill(2), (ss or "0").zfill(2)
                eh_f, em_f, es_f = (eh or "0").zfill(2), (em or "0").zfill(2), (es or "0").zfill(2)
                out_path = out_dir / f"{base_out}_{sh_f}_{sm_f}_{ss_f}__{eh_f}_{em_f}_{es_f}.mp4"
                start_sec = int(sh or 0) * 3600 + int(sm or 0) * 60 + int(ss or 0)
                end_sec = int(eh or 0) * 3600 + int(em or 0) * 60 + int(es or 0)

        clip_duration = max(1.0, float((end_sec or 0) - (start_sec or 0))) if not is_full_video else 100.0
        self._set_running(True)

        try:
            # Handle YouTube transcript
            if source_tab == "yt":
                inc_transcript = self.query_one("#yt-transcript-inc", Checkbox).value
                no_video = self.query_one("#yt-transcript-novideo", Checkbox).value
                if inc_transcript or no_video:
                    v_id = extract_video_id(url)
                    if v_id:
                        txt_out = out_path.with_name(out_path.stem + "_transcript.txt")
                        self._log(f"[bold yellow]Fetching YouTube transcript for {v_id}...[/bold yellow]")
                        success, msg = await asyncio.to_thread(
                            download_and_filter_transcript,
                            v_id,
                            txt_out,
                            start_sec,
                            end_sec,
                            2.0,
                        )
                        self._log(
                            f"[bold #00ff66]✔[/] {msg}" if success else f"[bold red]✘ {msg}[/bold red]"
                        )
                    else:
                        self._log("[bold red]✘ Could not parse YouTube Video ID.[/bold red]")

                if no_video:
                    pbar.progress = 100
                    lbl_status.update("[bold #00ff66]Transcript saved (video skipped).[/]")
                    lbl_eta.update("Speed / ETA: N/A")
                    return

            # Resolve Kick m3u8 manifest via Puppeteer
            if source_tab == "kick":
                if not node_cmd:
                    self._log("[bold red]✘ Node.js missing from PATH.[/bold red]")
                    return
                if not GET_M3U8_SCRIPT.exists():
                    self._log(f"[bold red]✘ Missing {GET_M3U8_SCRIPT}[/bold red]")
                    return
                node_mods = find_node_modules_dir()
                if node_mods is None:
                    self._log(
                        "[bold red]✘ Puppeteer node_modules not found. Run `npm install` in submodules/spear-of-a-log.[/bold red]"
                    )
                    return

                lbl_status.update("[bold yellow]Fetching Kick manifest via Puppeteer...[/bold yellow]")
                self._log("[bold #00ff66][1/2] Fetching Kick manifest via Puppeteer...[/]")
                env = os.environ.copy()
                env["NODE_PATH"] = str(node_mods)
                proc = await asyncio.create_subprocess_exec(
                    node_cmd,
                    str(GET_M3U8_SCRIPT),
                    url,
                    env=env,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await proc.communicate()
                if proc.returncode != 0 or not stdout.decode().strip():
                    err_text = stderr.decode(errors="ignore").strip()
                    self._log(f"[bold red]✘ Failed to retrieve Kick manifest. {err_text}[/bold red]")
                    lbl_status.update("[bold red]Failed to retrieve Kick manifest.[/bold red]")
                    return
                target_stream = stdout.decode().strip()
            else:
                target_stream = url

            if not is_full_video and start_sec is not None and end_sec is not None:
                sh_str = f"{int(sh or 0):02d}:{int(sm or 0):02d}:{int(ss or 0):02d}"
                eh_str = f"{int(eh or 0):02d}:{int(em or 0):02d}:{int(es or 0):02d}"
                cmd.extend(["--download-sections", f"*{sh_str}-{eh_str}"])
                self._log(f"[bold #00ff66]Downloading segment {sh_str} -> {eh_str}...[/]")
            else:
                self._log("[bold #00ff66]Downloading FULL video...[/]")

            cmd.extend(
                [
                    "--progress-template",
                    "download:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s|%(progress._total_bytes_estimate_str)s",
                    target_stream,
                    "-o",
                    str(out_path),
                ]
            )

            self.download_process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=spear_runtime.subprocess_env(),
            )

            buffer = ""
            saw_auth_error = False
            assert self.download_process.stdout is not None
            while True:
                chunk = await self.download_process.stdout.read(256)
                if not chunk:
                    break
                buffer += chunk.decode(errors="ignore")
                lines = re.split(r"[\r\n]+", buffer)
                buffer = lines.pop()

                for raw_line in lines:
                    line = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", raw_line).strip()
                    if not line:
                        continue
                    if looks_like_auth_error(line):
                        saw_auth_error = True
                    if line.startswith("download:"):
                        parts = line.replace("download:", "").split("|")
                        if len(parts) >= 4:
                            pct_str, speed, eta, size = [p.strip() for p in parts[:4]]
                            clean_pct = pct_str.replace("%", "").strip()
                            if clean_pct not in ("NA", "N/A", "Unknown", ""):
                                try:
                                    pbar.progress = float(clean_pct)
                                except ValueError:
                                    pass
                            lbl_status.update(f"Downloading Stream ({pct_str} of ~{size})")
                            lbl_eta.update(f"Speed: {speed}  |  ETA: {eta}")
                    elif "time=" in line and "fps=" in line:
                        t_match = re.search(r"time=\s*(-?\d+):(\d+):(\d+(?:\.\d+)?)", line)
                        s_match = re.search(r"size=\s*(\S+)", line)
                        spd_match = re.search(r"speed=\s*(\S+)", line)
                        if t_match:
                            h, m, s = map(float, t_match.groups())
                            curr = max(0.0, h * 3600 + m * 60 + s)
                            if not is_full_video and clip_duration > 0:
                                pct = min(100.0, (curr / clip_duration) * 100.0)
                                pbar.progress = pct
                                lbl_status.update(f"Clipping with FFmpeg ({pct:.1f}%)")
                            else:
                                lbl_status.update(f"Processing Video ({int(curr)}s)")
                        lbl_eta.update(
                            f"Speed: {spd_match.group(1) if spd_match else '--'}  |  Size: {s_match.group(1) if s_match else '--'}"
                        )
                    else:
                        if line.startswith("[VideoConvertor]"):
                            lbl_status.update("[bold yellow]Recoding video format...[/bold yellow]")
                        elif line.startswith("[Merger]"):
                            lbl_status.update("[bold yellow]Merging audio & video...[/bold yellow]")
                        elif line.startswith("[ExtractAudio]"):
                            lbl_status.update("[bold yellow]Extracting audio...[/bold yellow]")
                        safe = line.replace("[", "\\[")
                        self._log(f"[dim]{safe}[/dim]")

            await self.download_process.wait()
            if self.download_process.returncode == 0:
                pbar.progress = 100
                lbl_status.update(f"[bold #00ff66]✔ Saved: {out_path.name}[/]")
                self._log(f"[bold #00ff66]✔ Download complete -> {out_path}[/]")
            else:
                lbl_status.update("[bold red]Download failed or cancelled.[/bold red]")
                self._log("[bold red]✘ Process failed or was cancelled.[/bold red]")
                if source_tab == "yt" and saw_auth_error:
                    self._log(f"[bold yellow]{AUTH_HINT}[/bold yellow]")
        except Exception as exc:
            lbl_status.update(f"[bold red]Error: {exc}[/bold red]")
            self._log(f"[bold red]✘ Runtime error: {exc}[/bold red]")
        finally:
            self.download_process = None
            self._set_running(False)

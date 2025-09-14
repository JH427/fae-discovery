from __future__ import annotations

import asyncio
import logging
import webbrowser
from typing import Any, Dict, List, Optional

from textual.app import App, ComposeResult
from textual.reactive import reactive
from textual import work
from textual.widgets import (
    Header,
    Footer,
    Input,
    Select,
    Button,
    Static,
    DataTable,
    TabbedContent,
    TabPane,
    Label,
    LoadingIndicator,
    ProgressBar,
)
from textual.containers import Horizontal, Vertical, VerticalScroll

# Log widget compatibility
LogWidget = None
try:
    from textual.widgets import TextLog as LogWidget  # type: ignore
except Exception:
    try:
        from textual.widgets import Log as LogWidget  # type: ignore
    except Exception:
        LogWidget = None

from ..config import get_settings
from ..db import init_db, list_leads as db_list_leads
from ..graph import build_graph
from ..logging_util import setup_logging


class DiscoveryTextualApp(App):
    TITLE = "Fully Automated Enterprises LLC — Discovery AI Agent"
    SUB_TITLE = "Current Opportunities Finder"

    CSS = """
    Screen { layout: vertical; }
    #main { layout: horizontal; height: 1fr; }
    #sidebar { width: 42; min-width: 36; height: 1fr; padding: 1 1; border: solid #444; overflow-y: auto; }
    #content { width: 1fr; height: 1fr; padding: 1; }
    .controls Input, .controls Select, .controls Button { margin-bottom: 1; }
    .status { color: #9aa0a6; }
    .good { background: #073b3a; }
    .warn { background: #3b2f07; }
    #monitor { height: 1fr; }
    #progress { dock: top; margin-bottom: 1; }
    .error { color: #ff6b6b; }
    """

    BINDINGS = [
        ("r", "run_discovery", "Run"),
        ("c", "cancel_run", "Cancel"),
        ("s", "refresh_saved", "Refresh Saved"),
        ("o", "open_selected", "Open URL"),
        ("q", "quit", "Quit"),
    ]

    leads: reactive[List[Dict[str, Any]]] = reactive([], layout=True)
    saved: reactive[List[Dict[str, Any]]] = reactive([], layout=True)
    running: reactive[bool] = reactive(False)
    _cancel_requested: bool = False

    def compose(self) -> ComposeResult:
        settings = get_settings()
        init_db(settings.database_path)
        self.logger = setup_logging(settings.log_file)

        yield Header(show_clock=True)
        with Horizontal(id="main"):
            with VerticalScroll(id="sidebar", classes="controls"):
                yield Label("Niche / keywords")
                self.input_niche = Input(value="AI automation", placeholder="Niche / keywords", id="niche")
                yield self.input_niche
                yield Label("Location (optional)")
                self.input_location = Input(placeholder="Location (optional)", id="location")
                yield self.input_location
                yield Label("Provider")
                self.select_provider = Select((("auto", ""), ("tavily", "tavily"), ("serpapi", "serpapi"), ("serper", "serper"), ("exa", "exa"), ("duckduckgo", "duckduckgo")), prompt="provider", id="provider")
                yield self.select_provider
                yield Label("Results per query")
                self.input_results = Input(value=str(settings.results_per_query), id="results")
                yield self.input_results
                yield Label("Time range")
                self.select_time = Select((("any", "any"), ("week", "week"), ("month", "month"), ("3 months", "3months")), prompt="time", id="time")
                self.select_time.value = settings.time_range if settings.time_range in ("any", "week", "month", "3months") else "month"
                yield self.select_time
                yield Button("Run Discovery [r]", id="run", variant="success")
                yield Button("Cancel [c]", id="cancel", variant="warning")
                yield Button("Refresh Saved [s]", id="refresh")
                self.status = Static("Ready", id="status", classes="status")
                yield self.status
                self.error_box = Static("", id="error", classes="error")
                yield self.error_box
            with Vertical(id="content"):
                with TabbedContent():
                    with TabPane("Monitor", id="tab_monitor"):
                        with Vertical(id="monitor"):
                            self.spinner = LoadingIndicator()
                            self.spinner.display = False  # keep hidden; we stream logs
                            yield self.spinner
                            self.progress = ProgressBar(total=5, id="progress")
                            yield self.progress
                            if LogWidget is not None:
                                try:
                                    self.monitor_log = LogWidget(highlight=True, markup=False)  # type: ignore
                                except Exception:
                                    self.monitor_log = LogWidget()  # type: ignore
                            else:
                                self.monitor_log = Static(id="log")
                                self._monitor_log_buffer: list[str] = []
                            yield self.monitor_log
                    with TabPane("Leads (new)", id="tab_new"):
                        self.table_new = DataTable(id="table_new")
                        yield self.table_new
                    with TabPane("Saved", id="tab_saved"):
                        self.table_saved = DataTable(id="table_saved")
                        yield self.table_saved
        yield Footer()

    def on_mount(self) -> None:
        try:
            self.title = "Fully Automated Enterprises LLC — Discovery AI Agent"
        except Exception:
            pass
        for table in (self.table_new, self.table_saved):
            table.cursor_type = "row"
            table.add_columns("Score", "Company", "Role", "Title", "URL", "Notes", "Posted")
        self._set_running(False)
        self.refresh_saved()
        self._cancel_requested = False
        # Pipe logger output into the Monitor log
        try:
            class UILogHandler(logging.Handler):
                def __init__(self, app: "DiscoveryTextualApp"):
                    super().__init__()
                    self.app = app

                def emit(self, record: logging.LogRecord) -> None:
                    msg = self.format(record)
                    # If running on UI thread, write directly; otherwise marshal
                    try:
                        from threading import get_ident
                        if getattr(self.app, "_thread_id", None) == get_ident():
                            self.app._log_write(msg)
                        else:
                            self.app.call_from_thread(self.app._log_write, msg)
                    except Exception:
                        try:
                            self.app._log_write(msg)
                        except Exception:
                            pass

            h = UILogHandler(self)
            h.setLevel(self.logger.level)
            fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")
            h.setFormatter(fmt)
            self.logger.addHandler(h)
            if hasattr(self, "monitor_log") and hasattr(self.monitor_log, "auto_scroll"):
                try:
                    self.monitor_log.auto_scroll = True  # type: ignore[attr-defined]
                except Exception:
                    pass
        except Exception:
            pass

    def on_button_pressed(self, event) -> None:
        bid = getattr(event.button, "id", "")
        if bid == "run":
            self.action_run_discovery()
        elif bid == "cancel":
            self.action_cancel_run()
        elif bid == "refresh":
            self.action_refresh_saved()

    def action_quit(self) -> None:
        self.exit()

    def action_open_selected(self) -> None:
        table = self.table_new if self.table_new.has_focus else self.table_saved
        if table.row_count == 0 or table.cursor_row is None:
            return
        row = table.get_row_at(table.cursor_row)
        url = row[4]
        if isinstance(url, str) and url.startswith("http"):
            webbrowser.open(url)

    @work(exclusive=True)
    async def refresh_saved(self) -> None:
        try:
            settings = get_settings()
            items = await asyncio.to_thread(db_list_leads, settings.database_path, 200, 0)
            self.saved = items
            self._render_table(self.table_saved, self.saved)
        except Exception as e:
            self._error(str(e))

    def _render_table(self, table: DataTable, items: List[Dict[str, Any]]):
        table.clear(True)
        table.add_columns("Score", "Company", "Role", "Title", "URL", "Notes", "Posted")
        for l in items:
            score = l.get("score")
            style = None
            if isinstance(score, (int, float)):
                if score >= 75:
                    style = "good"
                elif score >= 50:
                    style = "warn"
            table.add_row(
                str(score if score is not None else ""),
                l.get("company", ""),
                l.get("role", ""),
                l.get("source_title", ""),
                l.get("source_url", ""),
                (l.get("notes", "") or "")[:120],
                l.get("date_posted", ""),
                label=style,
            )

    def _error(self, msg: str):
        self.error_box.update(msg)
        self.logger.error(msg)

    def _info(self, msg: str):
        self.status.update(msg)
        self.logger.info(msg)

    def _set_running(self, running: bool):
        self.running = running
        # Keep spinner off; we stream logs
        try:
            self.spinner.display = False
        except Exception:
            pass
        if running:
            self.progress.update(total=5, progress=0)
            self._log_clear()
            self._log_write("Starting discovery...")

    def _progress_event(self, event: str, payload: Dict[str, Any]):
        stage_map = {"generate_queries": 1, "search_web": 2, "fetch_pages": 3, "extract_leads": 4, "score_and_save": 5}
        if ":" in event:
            stage, phase = event.split(":", 1)
        else:
            stage, phase = event, ""
        if stage == "cancelled":
            self._log_write("Cancelled.")
            return
        if phase == "start":
            msg = f"-> {stage.replace('_', ' ').title()}..."
            self._log_write(msg)
            self.logger.info(msg)
        elif phase == "end":
            idx = stage_map.get(stage, 0)
            if idx:
                self.progress.update(total=5, progress=idx)
            detail = ", ".join(f"{k}={v}" for k, v in payload.items())
            msg = f"ok {stage.replace('_', ' ').title()} {detail}"
            self._log_write(msg)
            self.logger.info(msg)
        elif stage == "search_web" and phase == "query":
            msg = f"search: {payload.get('index')}. {payload.get('query')}"
            self._log_write(msg)
            self.logger.info(msg)
        elif stage == "fetch_pages" and phase == "item":
            msg = f"fetch: {payload.get('index')}. {payload.get('url')}"
            self._log_write(msg)
            self.logger.info(msg)
        elif stage in ("search_web", "fetch_pages") and phase == "skip":
            reason = payload.get("reason")
            title = payload.get("title") or ""
            idx = payload.get("index") or ""
            msg = f"skip: {stage} {idx} {reason} {title}"
            self._log_write(msg)
            self.logger.info(msg)
        elif stage == "search_web" and phase == "error":
            msg = f"search error: {payload.get('index')}: {payload.get('error')}"
            self._log_write(msg)
            self.logger.warning(msg)

    @work(exclusive=True)
    async def _start_run(self, niche: str, location: Optional[str], provider: Optional[str], results: int, time_range: str):
        self._set_running(True)
        self._info("Running discovery... this may take up to a minute.")

        # Reset cancel flag
        self._cancel_requested = False

        def on_progress(event: str, payload: Dict[str, Any]):
            self.call_from_thread(self._progress_event, event, payload)

        graph = build_graph(on_progress=on_progress, should_cancel=lambda: self._cancel_requested)
        state: Dict[str, Any] = {
            "niche": niche,
            "location": location,
            "provider": provider,
            "results_per_query": results,
            "time_range": time_range,
            "cancel": False,
        }

        def run_graph():
            try:
                return graph.invoke(state)
            except Exception as e:
                return {"error": str(e)}

        result = await asyncio.to_thread(run_graph)
        if isinstance(result, dict) and result.get("error"):
            self._error(result.get("error"))
            self._set_running(False)
            return
        leads = result.get("leads", [])
        self.leads = leads
        self._render_table(self.table_new, self.leads)
        self._info(f"Found {len(leads)} leads. Saved to DB.")
        self._log_write(f"Done. Found {len(leads)} leads.")
        self._set_running(False)

    def action_refresh_saved(self) -> None:
        self.refresh_saved()

    def action_run_discovery(self) -> None:
        niche = (self.input_niche.value or "AI automation").strip()
        location = (self.input_location.value or "").strip() or None
        provider = self.select_provider.value or None
        try:
            results = int(self.input_results.value or "6")
        except Exception:
            results = 6
        time_range = self.select_time.value or "month"
        try:
            self.query_one(TabbedContent).active = "tab_monitor"
        except Exception:
            pass
        if not get_settings().openai_api_key:
            self._error("OPENAI_API_KEY missing in environment.")
            return
        # Immediate feedback in Monitor
        self._set_running(True)
        self._start_run(niche, location, provider, results, time_range)

    def action_cancel_run(self) -> None:
        # Soft cancel: will take effect at next stage boundary
        self._cancel_requested = True
        self._log_write("Cancel requested. Will stop after current stage.")

    # Logging helpers
    def _log_write(self, text: str) -> None:
        if hasattr(self.monitor_log, "write_line"):
            try:
                self.monitor_log.write_line(text)
                return
            except Exception:
                pass
        if hasattr(self.monitor_log, "write"):
            try:
                self.monitor_log.write(text + "\n")
                return
            except Exception:
                pass
        if not hasattr(self, "_monitor_log_buffer"):
            self._monitor_log_buffer = []  # type: ignore[attr-defined]
        self._monitor_log_buffer.append(text)  # type: ignore[attr-defined]
        self.monitor_log.update("\n".join(self._monitor_log_buffer[-200:]))  # type: ignore[attr-defined]

    def _log_clear(self) -> None:
        if hasattr(self.monitor_log, "clear"):
            try:
                self.monitor_log.clear()
                return
            except Exception:
                pass
        if hasattr(self, "_monitor_log_buffer"):
            self._monitor_log_buffer = []  # type: ignore[attr-defined]
            self.monitor_log.update("")


def run():
    DiscoveryTextualApp().run()

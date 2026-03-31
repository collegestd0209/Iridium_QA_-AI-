"""
Iridium QA — AI Test Automation Dashboard
Production-grade Tkinter UI with live theme switching.

Run with:  python iridium_ui.py
"""

import os
import sys
import re
import queue
import subprocess
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

ROOT_DIR = Path(__file__).parent

# ─────────────────────────────────────────────────────────────────────────────
# THEMES
# ─────────────────────────────────────────────────────────────────────────────

THEMES = {
    "dark": {
        "bg":           "#1e1e1e",
        "bg_panel":     "#252526",
        "bg_input":     "#2d2d2d",
        "bg_console":   "#0d0d0d",
        "bg_sidebar":   "#181818",
        "bg_card":      "#2a2a2a",
        "bg_btn":       "#3c3c3c",
        "bg_header":    "#0f0f1a",
        "fg":           "#ffffff",
        "fg_muted":     "#888888",
        "fg_console":   "#00ff00",
        "accent":       "#4a9eff",
        "accent2":      "#4ec94e",
        "accent_warn":  "#f0c040",
        "accent_err":   "#ff5555",
        "accent_cyan":  "#00d4d4",
        "sidebar_sel":  "#2a2d2e",
        "border":       "#3a3a3a",
    },
    "light": {
        "bg":           "#f0f0f0",
        "bg_panel":     "#ffffff",
        "bg_input":     "#e8e8e8",
        "bg_console":   "#1a1a2e",
        "bg_sidebar":   "#e0e0e0",
        "bg_card":      "#ffffff",
        "bg_btn":       "#cccccc",
        "bg_header":    "#1e293b",
        "fg":           "#1a1a1a",
        "fg_muted":     "#555555",
        "fg_console":   "#00dd00",
        "accent":       "#0066cc",
        "accent2":      "#228b22",
        "accent_warn":  "#cc8800",
        "accent_err":   "#cc2222",
        "accent_cyan":  "#007a7a",
        "sidebar_sel":  "#c8d0d8",
        "border":       "#bbbbbb",
    },
}

FNT_LOGO    = ("Segoe UI", 14, "bold")
FNT_TITLE   = ("Segoe UI", 13, "bold")
FNT_HEAD    = ("Segoe UI", 10, "bold")
FNT_LABEL   = ("Segoe UI", 9)
FNT_LABEL_B = ("Segoe UI", 9, "bold")
FNT_BTN     = ("Segoe UI", 9, "bold")
FNT_MONO    = ("Consolas", 9)
FNT_SMALL   = ("Segoe UI", 8)


# ─────────────────────────────────────────────────────────────────────────────
# ENV HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _read_env() -> dict:
    p = ROOT_DIR / ".env"
    env: dict = {}
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, _, v = ln.partition("=")
                env[k.strip()] = v.strip()
    return env


def _write_env(env: dict):
    p = ROOT_DIR / ".env"
    lines: list[str] = []
    done: set[str] = set()
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k = s.split("=")[0].strip()
                if k in env:
                    lines.append(f"{k}={env[k]}")
                    done.add(k)
                else:
                    lines.append(ln)
            else:
                lines.append(ln)
    for k, v in env.items():
        if k not in done:
            lines.append(f"{k}={v}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN APPLICATION
# ─────────────────────────────────────────────────────────────────────────────

class IridiumApp(tk.Tk):

    SUITES = [
        ("ui",  "UI Tests",       "tests/ui/"),
        ("api", "API Tests",      "tests/api/"),
        ("db",  "Database Tests", "tests/database/"),
        ("ai",  "AI Tests",       "tests/ai/"),
    ]

    # ── Init ───────────────────────────────────────────────────────────────

    def __init__(self):
        super().__init__()
        self._theme_name = "dark"
        self._th = THEMES["dark"]
        self._current_tab = "dashboard"
        self._running = False
        self._runner_proc = None
        self._log_queue: queue.Queue = queue.Queue()
        self._clock_started = False
        self._poller_started = False

        # Counters
        self._passed = 0
        self._failed = 0
        self._skipped = 0
        self._exec_time = 0.0
        self._start_time = 0.0

        # Console history (survives theme rebuild)
        self._dash_history: list[tuple[str, str]] = []
        self._detect_history: list[tuple[str, str]] = []
        self._runner_history: list[tuple[str, str]] = []

        # Tk variables (survive theme rebuild)
        self._project_url_var   = tk.StringVar()
        self._frontend_url_var  = tk.StringVar()
        self._backend_url_var   = tk.StringVar()
        self._username_var      = tk.StringVar()
        self._password_var      = tk.StringVar()
        self._advanced_mode     = tk.BooleanVar(value=False)
        self._gemini_key_var    = tk.StringVar()
        self._show_key_var      = tk.BooleanVar(value=False)
        self._sb_var            = tk.StringVar(value="Ready")
        self._setup_msg         = tk.StringVar()
        self._detect_msg        = tk.StringVar()
        self._runner_msg        = tk.StringVar()
        self._key_msg           = tk.StringVar()
        self._suite_vars = {k: tk.BooleanVar(value=(k in ("ui", "api"))) for k, _, _ in self.SUITES}

        self._setup_window()
        self._build()
        self._show_tab("dashboard")
        self._load_initial_data()

        if not self._clock_started:
            self._clock_started = True
            self._tick_clock()
        if not self._poller_started:
            self._poller_started = True
            self._poll_queue()

    # ── Window ─────────────────────────────────────────────────────────────

    def _setup_window(self):
        self.title("Iridium QA — AI Test Automation")
        self.geometry("1100x720")
        self.minsize(960, 620)
        self.configure(bg=self._th["bg"])
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"1100x720+{(sw-1100)//2}+{(sh-720)//2}")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Full build (called on init AND on theme toggle) ────────────────────

    def _build(self):
        th = self._th

        # Header
        self._header = tk.Frame(self, bg=th["bg_header"], height=50)
        self._header.pack(fill="x")
        self._header.pack_propagate(False)
        self._build_header()

        # Body
        body = tk.Frame(self, bg=th["bg"])
        body.pack(fill="both", expand=True)

        self._sidebar = tk.Frame(body, bg=th["bg_sidebar"], width=180)
        self._sidebar.pack(fill="y", side="left")
        self._sidebar.pack_propagate(False)
        self._build_sidebar()

        self._content = tk.Frame(body, bg=th["bg"])
        self._content.pack(fill="both", expand=True, side="left")

        self._tabs: dict[str, tk.Frame] = {}
        for key in ("dashboard", "setup", "detect", "runner", "reports", "settings"):
            f = tk.Frame(self._content, bg=th["bg"])
            f.place(relx=0, rely=0, relwidth=1, relheight=1)
            self._tabs[key] = f

        self._build_dashboard()
        self._build_setup()
        self._build_detect()
        self._build_runner()
        self._build_reports()
        self._build_settings()

        # Status bar
        sb = tk.Frame(self, bg=th["bg_panel"], height=24)
        sb.pack(fill="x", side="bottom")
        sb.pack_propagate(False)
        tk.Label(sb, textvariable=self._sb_var, font=FNT_SMALL,
                 bg=th["bg_panel"], fg=th["fg_muted"], padx=12).pack(side="left")

    # ── Header ─────────────────────────────────────────────────────────────

    def _build_header(self):
        th = self._th
        h = self._header

        tk.Label(h, text="  ⬡ IRIDIUM QA", font=FNT_LOGO,
                 bg=th["bg_header"], fg=th["accent"]).pack(side="left", padx=(14, 0))
        tk.Label(h, text="AI-Powered Testing", font=FNT_SMALL,
                 bg=th["bg_header"], fg="#7a8a9a").pack(side="left", padx=(8, 0))

        right = tk.Frame(h, bg=th["bg_header"])
        right.pack(side="right", padx=14)

        # Status dot
        self._status_dot = tk.Label(right, text="●", font=FNT_LABEL_B,
                                     bg=th["bg_header"], fg=th["accent2"])
        self._status_dot.pack(side="right", padx=(6, 0))
        self._status_text = tk.Label(right, text="Ready", font=FNT_SMALL,
                                      bg=th["bg_header"], fg="#7a8a9a")
        self._status_text.pack(side="right")

        # Clock
        self._clock_lbl = tk.Label(right, text="", font=FNT_MONO,
                                    bg=th["bg_header"], fg="#7a8a9a")
        self._clock_lbl.pack(side="right", padx=(0, 20))

        # Theme button
        btn_text = "☀ Light" if self._theme_name == "dark" else "☾ Dark"
        tk.Button(right, text=btn_text, font=FNT_BTN,
                  bg=th["bg_btn"], fg="#ffffff", relief="flat",
                  cursor="hand2", padx=8, pady=2,
                  command=self._toggle_theme).pack(side="right", padx=(0, 14))

    # ── Sidebar ────────────────────────────────────────────────────────────

    def _build_sidebar(self):
        th = self._th
        sb = self._sidebar
        self._nav_btns: dict[str, tk.Label] = {}

        NAV = [
            ("dashboard", "  Dashboard"),
            ("setup",     "  Project Setup"),
            ("detect",    "  Auto Detect"),
            ("runner",    "  Test Runner"),
            ("reports",   "  Reports"),
            ("settings",  "  Settings"),
        ]

        tk.Frame(sb, bg=th["bg_sidebar"], height=12).pack(fill="x")

        for key, text in NAV:
            lbl = tk.Label(sb, text=text, font=FNT_LABEL_B, bg=th["bg_sidebar"],
                           fg=th["fg_muted"], anchor="w", padx=10, pady=10, cursor="hand2")
            lbl.pack(fill="x")
            lbl.bind("<Button-1>", lambda e, k=key: self._show_tab(k))
            lbl.bind("<Enter>", lambda e, l=lbl: l.config(fg=self._th["fg"]))
            lbl.bind("<Leave>", lambda e, l=lbl, k=key:
                     l.config(fg=self._th["fg"] if self._current_tab == k else self._th["fg_muted"]))
            self._nav_btns[key] = lbl

        tk.Frame(sb, bg=th["border"], height=1).pack(fill="x", padx=10, pady=8)
        tk.Label(sb, text="v2.0 · Iridium", font=FNT_SMALL,
                 bg=th["bg_sidebar"], fg=th["fg_muted"]).pack(side="bottom", pady=8)

    def _show_tab(self, key: str):
        self._current_tab = key
        for k, f in self._tabs.items():
            f.lift() if k == key else f.lower()
        for k, btn in self._nav_btns.items():
            is_sel = (k == key)
            btn.config(bg=self._th["sidebar_sel"] if is_sel else self._th["bg_sidebar"],
                       fg=self._th["fg"] if is_sel else self._th["fg_muted"])

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: DASHBOARD
    # ═════════════════════════════════════════════════════════════════════════

    def _build_dashboard(self):
        th = self._th
        f = self._tabs["dashboard"]

        tk.Label(f, text="Dashboard", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Label(f, text="Test Results Overview", font=FNT_LABEL,
                 bg=th["bg"], fg=th["fg_muted"]).pack(anchor="w", padx=24)

        # Cards
        grid = tk.Frame(f, bg=th["bg"])
        grid.pack(fill="x", padx=24, pady=(12, 0))
        card_defs = [
            ("Passed",     "passed",   th["accent2"]),
            ("Failed",     "failed",   th["accent_err"]),
            ("Skipped",    "skipped",  th["accent_warn"]),
            ("Pass Rate",  "rate",     th["accent"]),
            ("Total Tests","total",    th["accent_cyan"]),
            ("Exec Time",  "time",     th["accent_warn"]),
        ]
        self._card_vals: dict[str, tk.Label] = {}
        for i, (title, key, color) in enumerate(card_defs):
            card = tk.Frame(grid, bg=th["bg_card"], highlightbackground=th["border"], highlightthickness=1)
            card.grid(row=i // 3, column=i % 3, padx=6, pady=6, sticky="ew")
            tk.Frame(card, bg=color, height=3).pack(fill="x")
            inner = tk.Frame(card, bg=th["bg_card"], padx=14, pady=10)
            inner.pack(fill="both")
            tk.Label(inner, text=title.upper(), font=FNT_SMALL,
                     bg=th["bg_card"], fg=th["fg_muted"]).pack(anchor="w")
            val = tk.Label(inner, text="—", font=("Segoe UI", 22, "bold"),
                           bg=th["bg_card"], fg=color)
            val.pack(anchor="w")
            self._card_vals[key] = val
        for c in range(3):
            grid.columnconfigure(c, weight=1)

        # Console log
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=(12, 0))
        tk.Label(f, text="Activity Log", font=FNT_HEAD, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(8, 2))
        con_frame = tk.Frame(f, bg=th["bg_console"], highlightbackground=th["border"], highlightthickness=1)
        con_frame.pack(fill="both", expand=True, padx=24, pady=(0, 14))
        self._dash_log = scrolledtext.ScrolledText(
            con_frame, font=FNT_MONO, bg=th["bg_console"], fg=th["fg_console"],
            insertbackground=th["fg_console"], relief="flat", bd=0, wrap="word",
            state="disabled", height=6)
        self._dash_log.pack(fill="both", expand=True, padx=4, pady=4)
        # Restore history
        for text, color in self._dash_history:
            self._con_write(self._dash_log, text, color)

    def _update_cards(self):
        total = self._passed + self._failed + self._skipped
        rate = f"{int(self._passed / total * 100)}%" if total > 0 else "—"
        for key, val in [("passed", str(self._passed)), ("failed", str(self._failed)),
                         ("skipped", str(self._skipped)), ("rate", rate),
                         ("total", str(total)), ("time", f"{self._exec_time:.1f}s")]:
            if key in self._card_vals:
                self._card_vals[key].config(text=val)

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: PROJECT SETUP
    # ═════════════════════════════════════════════════════════════════════════

    def _build_setup(self):
        th = self._th
        f = self._tabs["setup"]

        tk.Label(f, text="Project Setup", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Label(f, text="Configure your project URL(s). Changes save to config.yaml.",
                 font=FNT_LABEL, bg=th["bg"], fg=th["fg_muted"]).pack(anchor="w", padx=24)
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=10)

        # Mode toggle
        mode_row = tk.Frame(f, bg=th["bg"])
        mode_row.pack(anchor="w", padx=24, pady=(0, 6))
        tk.Label(mode_row, text="URL Mode:", font=FNT_LABEL_B,
                 bg=th["bg"], fg=th["fg"]).pack(side="left")

        self._single_frame = tk.Frame(f, bg=th["bg"])
        self._adv_frame = tk.Frame(f, bg=th["bg"])

        tk.Radiobutton(mode_row, text="Single URL", variable=self._advanced_mode,
                       value=False, font=FNT_LABEL, bg=th["bg"], fg=th["fg"],
                       selectcolor=th["bg_input"], activebackground=th["bg"],
                       command=self._toggle_url_mode).pack(side="left", padx=(10, 0))
        tk.Radiobutton(mode_row, text="Frontend + Backend", variable=self._advanced_mode,
                       value=True, font=FNT_LABEL, bg=th["bg"], fg=th["fg"],
                       selectcolor=th["bg_input"], activebackground=th["bg"],
                       command=self._toggle_url_mode).pack(side="left", padx=(8, 0))

        # Single URL frame
        sf = self._single_frame
        tk.Label(sf, text="Project URL", font=FNT_LABEL_B, bg=th["bg"], fg=th["fg"]).pack(anchor="w")
        self._make_entry(sf, self._project_url_var).pack(fill="x", pady=(2, 0), ipady=6)

        # Advanced frame
        af = self._adv_frame
        tk.Label(af, text="Frontend URL", font=FNT_LABEL_B, bg=th["bg"], fg=th["fg"]).pack(anchor="w")
        self._make_entry(af, self._frontend_url_var).pack(fill="x", pady=(2, 8), ipady=6)
        tk.Label(af, text="Backend URL", font=FNT_LABEL_B, bg=th["bg"], fg=th["fg"]).pack(anchor="w")
        self._make_entry(af, self._backend_url_var).pack(fill="x", pady=(2, 0), ipady=6)

        self._toggle_url_mode()

        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=12)

        # Credentials
        tk.Label(f, text="Test Credentials (optional)", font=FNT_HEAD,
                 bg=th["bg"], fg=th["fg"]).pack(anchor="w", padx=24)
        cred = tk.Frame(f, bg=th["bg"])
        cred.pack(fill="x", padx=24, pady=(6, 0))
        tk.Label(cred, text="Username / Email", font=FNT_LABEL_B,
                 bg=th["bg"], fg=th["fg"]).grid(row=0, column=0, sticky="w")
        self._make_entry(cred, self._username_var, w=34).grid(row=1, column=0, sticky="ew", ipady=5, padx=(0, 12), pady=(2, 0))
        tk.Label(cred, text="Password", font=FNT_LABEL_B,
                 bg=th["bg"], fg=th["fg"]).grid(row=0, column=1, sticky="w")
        self._make_entry(cred, self._password_var, w=34, show="•").grid(row=1, column=1, sticky="ew", ipady=5, pady=(2, 0))
        cred.columnconfigure(0, weight=1)
        cred.columnconfigure(1, weight=1)

        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=12)

        # Buttons
        btn_row = tk.Frame(f, bg=th["bg"])
        btn_row.pack(anchor="w", padx=24)
        self._make_btn(btn_row, "Save Config", self._save_config, th["accent"]).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Auto Detect", self._goto_detect, th["accent2"]).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Run Tests", lambda: self._show_tab("runner"), th["bg_btn"], fg=th["fg"]).pack(side="left")

        tk.Label(f, textvariable=self._setup_msg, font=FNT_LABEL,
                 bg=th["bg"], fg=th["accent2"]).pack(anchor="w", padx=24, pady=(6, 0))

    def _toggle_url_mode(self):
        self._single_frame.pack_forget()
        self._adv_frame.pack_forget()
        if self._advanced_mode.get():
            self._adv_frame.pack(fill="x", padx=24, pady=(0, 6))
        else:
            self._single_frame.pack(fill="x", padx=24, pady=(0, 6))

    def _save_config(self):
        try:
            from src.core.config_loader import ConfigLoader
            cfg = ConfigLoader()
            if self._advanced_mode.get():
                fe = self._frontend_url_var.get().strip()
                be = self._backend_url_var.get().strip()
                if not fe:
                    messagebox.showwarning("Missing", "Frontend URL is required.", parent=self)
                    return
                cfg.base_url = fe
                cfg.api_base_url = be or (fe.rstrip("/") + "/api")
            else:
                url = self._project_url_var.get().strip()
                if not url:
                    messagebox.showwarning("Missing", "Project URL is required.", parent=self)
                    return
                cfg.base_url = url
                cfg.api_base_url = url.rstrip("/") + "/api"
            cfg.set("credentials", "username", self._username_var.get().strip())
            cfg.set("credentials", "password", self._password_var.get().strip())
            cfg.save()
            self._setup_msg.set("Config saved.")
            self._log("Config saved — " + cfg.base_url)
        except Exception as exc:
            self._setup_msg.set(f"Error: {exc}")

    def _goto_detect(self):
        self._save_config()
        self._show_tab("detect")
        self.after(300, self._run_detect)

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: AUTO DETECT
    # ═════════════════════════════════════════════════════════════════════════

    def _build_detect(self):
        th = self._th
        f = self._tabs["detect"]

        tk.Label(f, text="Auto Detect", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Label(f, text="Crawl your project with Playwright + Gemini AI to detect selectors and APIs.",
                 font=FNT_LABEL, bg=th["bg"], fg=th["fg_muted"]).pack(anchor="w", padx=24)
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=10)

        # Info box
        info = tk.Frame(f, bg=th["bg_card"], highlightbackground=th["border"], highlightthickness=1)
        info.pack(fill="x", padx=24, pady=(0, 10))
        inner = tk.Frame(info, bg=th["bg_card"], padx=14, pady=10)
        inner.pack(fill="x")
        for txt in ["Crawls homepage with headless Chromium",
                     "Detects login form selectors (email / password / button)",
                     "Probes 15+ common API endpoints",
                     "Writes all findings to config.yaml"]:
            tk.Label(inner, text="  • " + txt, font=FNT_LABEL,
                     bg=th["bg_card"], fg=th["fg_muted"]).pack(anchor="w")

        btn_row = tk.Frame(f, bg=th["bg"])
        btn_row.pack(anchor="w", padx=24, pady=(0, 8))
        self._detect_btn = self._make_btn(btn_row, "Run Auto Detect", self._run_detect, th["accent"])
        self._detect_btn.pack(side="left")
        tk.Label(btn_row, textvariable=self._detect_msg, font=FNT_LABEL,
                 bg=th["bg"], fg=th["accent2"], padx=10).pack(side="left")

        tk.Label(f, text="Detection Log", font=FNT_HEAD, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24)
        con = tk.Frame(f, bg=th["bg_console"], highlightbackground=th["border"], highlightthickness=1)
        con.pack(fill="both", expand=True, padx=24, pady=(4, 14))
        self._detect_con = scrolledtext.ScrolledText(
            con, font=FNT_MONO, bg=th["bg_console"], fg=th["fg_console"],
            insertbackground=th["fg_console"], relief="flat", bd=0, wrap="word",
            state="disabled")
        self._detect_con.pack(fill="both", expand=True, padx=4, pady=4)
        for text, color in self._detect_history:
            self._con_write(self._detect_con, text, color)

    def _detect_log(self, msg: str, level: str = "info"):
        color_map = {"info": self._th["fg_console"], "success": self._th["accent2"],
                     "warning": self._th["accent_warn"], "error": self._th["accent_err"]}
        color = color_map.get(level, self._th["fg_console"])
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        self._detect_history.append((line, color))
        try:
            self._con_write(self._detect_con, line, color)
        except Exception:
            pass

    def _run_detect(self):
        if self._running:
            return
        from src.core.config_loader import ConfigLoader
        cfg = ConfigLoader()
        if not cfg.base_url:
            messagebox.showwarning("No URL", "Set a Project URL in Project Setup first.", parent=self)
            self._show_tab("setup")
            return
        if not cfg.gemini_api_key:
            messagebox.showwarning("No Key", "Set GEMINI_API_KEY in Settings first.", parent=self)
            self._show_tab("settings")
            return

        self._running = True
        self._detect_btn.config(state="disabled", text="Detecting…")
        self._set_status("Detecting...")

        threading.Thread(target=self._detect_worker,
                         args=(cfg.base_url, cfg.api_base_url), daemon=True).start()

    def _detect_worker(self, base_url, api_base_url):
        try:
            from src.ai.project_detector import ProjectDetector
            det = ProjectDetector(log_fn=lambda m, l="info": self.after(0, self._detect_log, m, l))
            result = det.detect(base_url, api_base_url)
            sel_n = sum(1 for v in result.get("selectors", {}).values() if v)
            ep_n = len(result.get("endpoints", []))
            def done():
                self._detect_btn.config(state="normal", text="Run Auto Detect")
                self._set_status("Completed")
                self._detect_msg.set(f"Done — {sel_n} selectors, {ep_n} endpoints")
                self._running = False
                self._load_initial_data()
            self.after(0, done)
        except Exception as exc:
            def err():
                self._detect_btn.config(state="normal", text="Run Auto Detect")
                self._detect_log(f"Error: {exc}", "error")
                self._set_status("Error")
                self._running = False
            self.after(0, err)

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: TEST RUNNER
    # ═════════════════════════════════════════════════════════════════════════

    def _build_runner(self):
        th = self._th
        f = self._tabs["runner"]

        tk.Label(f, text="Test Runner", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Label(f, text="Select suites and run. Results stream in real time.",
                 font=FNT_LABEL, bg=th["bg"], fg=th["fg_muted"]).pack(anchor="w", padx=24)
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=10)

        # Suite checkboxes
        suite_box = tk.Frame(f, bg=th["bg_card"], highlightbackground=th["border"], highlightthickness=1)
        suite_box.pack(fill="x", padx=24, pady=(0, 8))
        inner = tk.Frame(suite_box, bg=th["bg_card"], padx=14, pady=10)
        inner.pack(fill="x")
        tk.Label(inner, text="Test Suites", font=FNT_HEAD,
                 bg=th["bg_card"], fg=th["fg"]).pack(anchor="w", pady=(0, 6))
        cb_row = tk.Frame(inner, bg=th["bg_card"])
        cb_row.pack(fill="x")
        for i, (key, label, _) in enumerate(self.SUITES):
            tk.Checkbutton(cb_row, text=label, variable=self._suite_vars[key],
                           font=FNT_LABEL, bg=th["bg_card"], fg=th["fg"],
                           selectcolor=th["bg_input"],
                           activebackground=th["bg_card"]).grid(row=0, column=i, sticky="w", padx=(0, 18))

        # Buttons
        btn_row = tk.Frame(inner, bg=th["bg_card"])
        btn_row.pack(anchor="w", pady=(8, 0))
        self._run_all_btn = self._make_btn(btn_row, "Run All Tests",
                                            lambda: self._run_tests("all"), th["accent"])
        self._run_all_btn.pack(side="left", padx=(0, 8))
        self._run_sel_btn = self._make_btn(btn_row, "Run Selected",
                                            lambda: self._run_tests("selected"), th["accent2"])
        self._run_sel_btn.pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Stop", self._stop_tests, th["accent_err"]).pack(side="left")

        tk.Label(inner, textvariable=self._runner_msg, font=FNT_LABEL,
                 bg=th["bg_card"], fg=th["accent_warn"]).pack(anchor="w", pady=(6, 0))

        # Progress
        self._progress = ttk.Progressbar(f, mode="indeterminate", length=300)
        self._progress.pack(padx=24, anchor="w", pady=(0, 4))

        # Console
        con_hdr = tk.Frame(f, bg=th["bg"])
        con_hdr.pack(fill="x", padx=24)
        tk.Label(con_hdr, text="Output", font=FNT_HEAD, bg=th["bg"], fg=th["fg"]).pack(side="left")
        tk.Button(con_hdr, text="Clear", font=FNT_SMALL, bg=th["bg_btn"], fg=th["fg_muted"],
                  relief="flat", cursor="hand2",
                  command=lambda: self._clear_console(self._runner_con, self._runner_history)).pack(side="right")

        con = tk.Frame(f, bg=th["bg_console"], highlightbackground=th["border"], highlightthickness=1)
        con.pack(fill="both", expand=True, padx=24, pady=(4, 14))
        self._runner_con = scrolledtext.ScrolledText(
            con, font=FNT_MONO, bg=th["bg_console"], fg=th["fg_console"],
            insertbackground=th["fg_console"], relief="flat", bd=0, wrap="word",
            state="disabled")
        self._runner_con.pack(fill="both", expand=True, padx=4, pady=4)
        for text, color in self._runner_history:
            self._con_write(self._runner_con, text, color)

    def _run_tests(self, mode: str):
        if self._running:
            return

        if mode == "all":
            paths = ["tests/"]
        else:
            paths = [p for k, _, p in self.SUITES if self._suite_vars.get(k, tk.BooleanVar()).get()]
            if not paths:
                messagebox.showinfo("Nothing Selected", "Select at least one suite.", parent=self)
                return

        self._running = True
        self._passed = self._failed = self._skipped = 0
        self._exec_time = 0.0
        self._start_time = time.monotonic()

        self._run_all_btn.config(state="disabled")
        self._run_sel_btn.config(state="disabled")
        self._progress.start(10)
        self._set_status("Running...")
        self._runner_msg.set(f"Running: {', '.join(paths)}")

        ts = datetime.now().strftime("%H:%M:%S")
        self._runner_write(f"\n{'═'*56}\n[{ts}]  Test run started: {paths}\n{'═'*56}\n", self._th["accent"])
        threading.Thread(target=self._pytest_worker, args=(paths,), daemon=True).start()

    def _pytest_worker(self, paths: list[str]):
        xml_path = str(ROOT_DIR / "reports" / "results.xml")
        cmd = [
            sys.executable, "-m", "pytest",
            "--tb=short", "--no-header", "-v",
            f"--junitxml={xml_path}",
        ] + paths

        try:
            proc = subprocess.Popen(cmd, cwd=str(ROOT_DIR),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1)
            self._runner_proc = proc
            for line in proc.stdout:
                self._log_queue.put(("runner", line))
            proc.wait()
        except FileNotFoundError:
            self._log_queue.put(("runner", "ERROR: pytest not found. Run: pip install pytest\n"))
        except Exception as exc:
            self._log_queue.put(("runner", f"ERROR: {exc}\n"))

        self._log_queue.put(("done", xml_path))

    def _stop_tests(self):
        if self._runner_proc and self._runner_proc.poll() is None:
            self._runner_proc.terminate()
            self._runner_write("\n[STOPPED by user]\n", self._th["accent_err"])

    def _runner_write(self, text: str, color: str = None):
        c = color or self._th["fg_console"]
        self._runner_history.append((text, c))
        try:
            self._con_write(self._runner_con, text, c)
        except Exception:
            pass
        self._dash_history.append((text, c))
        try:
            self._con_write(self._dash_log, text, c)
        except Exception:
            pass

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: REPORTS
    # ═════════════════════════════════════════════════════════════════════════

    def _build_reports(self):
        th = self._th
        f = self._tabs["reports"]

        tk.Label(f, text="Reports", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=10)

        btn_row = tk.Frame(f, bg=th["bg"])
        btn_row.pack(anchor="w", padx=24, pady=(0, 10))
        self._make_btn(btn_row, "Refresh", self._refresh_reports, th["bg_btn"], fg=th["fg"]).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Open Report in Browser", self._open_report, th["accent"]).pack(side="left")

        list_frame = tk.Frame(f, bg=th["bg_card"], highlightbackground=th["border"], highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=24, pady=(0, 14))
        cols = ("File", "Size", "Modified")
        self._report_tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=14)
        for c in cols:
            self._report_tree.heading(c, text=c)
            self._report_tree.column(c, width=280 if c == "File" else 120)
        self._report_tree.pack(fill="both", expand=True, padx=4, pady=4)
        self._refresh_reports()

    def _refresh_reports(self):
        tree = self._report_tree
        for row in tree.get_children():
            tree.delete(row)
        rdir = ROOT_DIR / "reports"
        if rdir.exists():
            for p in sorted(rdir.glob("*.html"), key=lambda x: x.stat().st_mtime, reverse=True):
                st = p.stat()
                tree.insert("", "end", values=(
                    p.name,
                    f"{st.st_size // 1024} KB",
                    datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                ))

    def _open_report(self):
        rpt = ROOT_DIR / "reports" / "report.html"
        if not rpt.exists():
            messagebox.showinfo("No Report", "Run tests first to generate a report.", parent=self)
            return
        webbrowser.open(str(rpt.resolve()))

    # ═════════════════════════════════════════════════════════════════════════
    # TAB: SETTINGS
    # ═════════════════════════════════════════════════════════════════════════

    def _build_settings(self):
        th = self._th
        f = self._tabs["settings"]

        tk.Label(f, text="Settings", font=FNT_TITLE, bg=th["bg"], fg=th["fg"]).pack(
            anchor="w", padx=24, pady=(20, 2))
        tk.Label(f, text="API keys and configuration", font=FNT_LABEL,
                 bg=th["bg"], fg=th["fg_muted"]).pack(anchor="w", padx=24)
        tk.Frame(f, bg=th["border"], height=1).pack(fill="x", padx=24, pady=10)

        # Gemini key
        key_box = tk.Frame(f, bg=th["bg_card"], highlightbackground=th["border"], highlightthickness=1)
        key_box.pack(fill="x", padx=24, pady=(0, 10))
        ki = tk.Frame(key_box, bg=th["bg_card"], padx=14, pady=12)
        ki.pack(fill="x")
        tk.Label(ki, text="Gemini API Key", font=FNT_HEAD, bg=th["bg_card"], fg=th["fg"]).pack(anchor="w")
        tk.Label(ki, text="Saved in .env — never committed to git.",
                 font=FNT_SMALL, bg=th["bg_card"], fg=th["fg_muted"]).pack(anchor="w")

        key_row = tk.Frame(ki, bg=th["bg_card"])
        key_row.pack(fill="x", pady=(6, 0))
        self._gemini_entry = self._make_entry(key_row, self._gemini_key_var,
                                               show="" if self._show_key_var.get() else "•")
        self._gemini_entry.pack(side="left", fill="x", expand=True, ipady=5)

        def _toggle_vis():
            self._gemini_entry.config(show="" if self._show_key_var.get() else "•")

        tk.Checkbutton(key_row, text="Show", variable=self._show_key_var,
                       font=FNT_SMALL, bg=th["bg_card"], fg=th["fg_muted"],
                       selectcolor=th["bg_input"], activebackground=th["bg_card"],
                       command=_toggle_vis).pack(side="left", padx=(6, 0))

        self._make_btn(ki, "Save API Key", self._save_key, th["accent"]).pack(anchor="w", pady=(8, 0))
        tk.Label(ki, textvariable=self._key_msg, font=FNT_LABEL,
                 bg=th["bg_card"], fg=th["accent2"]).pack(anchor="w")

        # Config viewer
        tk.Label(f, text="Current config.yaml", font=FNT_HEAD,
                 bg=th["bg"], fg=th["fg"]).pack(anchor="w", padx=24, pady=(6, 2))
        cv = tk.Frame(f, bg=th["bg_console"], highlightbackground=th["border"], highlightthickness=1)
        cv.pack(fill="both", expand=True, padx=24, pady=(0, 6))
        self._cfg_text = scrolledtext.ScrolledText(
            cv, font=FNT_MONO, bg=th["bg_console"], fg=th["accent_cyan"],
            insertbackground=th["fg"], relief="flat", bd=0, wrap="word", state="disabled")
        self._cfg_text.pack(fill="both", expand=True, padx=4, pady=4)

        rb = tk.Frame(f, bg=th["bg"])
        rb.pack(anchor="w", padx=24, pady=(0, 14))
        self._make_btn(rb, "Reload Config", self._reload_cfg_view, th["bg_btn"], fg=th["fg"]).pack(side="left")

        self._reload_cfg_view()

    def _save_key(self):
        key = self._gemini_key_var.get().strip()
        if not key:
            messagebox.showwarning("Empty", "Enter the Gemini API key.", parent=self)
            return
        env = _read_env()
        env["GEMINI_API_KEY"] = key
        _write_env(env)
        os.environ["GEMINI_API_KEY"] = key
        try:
            from src.core.config_loader import ConfigLoader
            ConfigLoader().reload()
        except Exception:
            pass
        self._key_msg.set("API key saved to .env")
        self._log("Gemini API key updated.")

    def _reload_cfg_view(self):
        try:
            text = (ROOT_DIR / "config" / "config.yaml").read_text(encoding="utf-8")
        except Exception:
            text = "(config.yaml not found)"
        self._cfg_text.config(state="normal")
        self._cfg_text.delete("1.0", "end")
        self._cfg_text.insert("1.0", text)
        self._cfg_text.config(state="disabled")

    # ═════════════════════════════════════════════════════════════════════════
    # THEME TOGGLE — live rebuild
    # ═════════════════════════════════════════════════════════════════════════

    def _toggle_theme(self):
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        self._th = THEMES[self._theme_name]

        self.withdraw()  # hide during rebuild

        for child in self.winfo_children():
            child.destroy()

        self.configure(bg=self._th["bg"])
        self._build()
        self._show_tab(self._current_tab)

        self.deiconify()  # show rebuilt UI

    # ═════════════════════════════════════════════════════════════════════════
    # CLOCK & QUEUE POLLING
    # ═════════════════════════════════════════════════════════════════════════

    def _tick_clock(self):
        try:
            self._clock_lbl.config(text=datetime.now().strftime("%H:%M:%S"))
        except Exception:
            pass
        self.after(1000, self._tick_clock)

    def _poll_queue(self):
        th = self._th
        try:
            while True:
                tag, payload = self._log_queue.get_nowait()
                if tag == "runner":
                    line: str = payload
                    if "PASSED" in line:
                        color = th["accent2"]
                    elif "FAILED" in line or "ERROR" in line:
                        color = th["accent_err"]
                    elif "SKIPPED" in line:
                        color = th["accent_warn"]
                    elif line.startswith("=") and ("passed" in line or "failed" in line):
                        color = th["accent"]
                        m = re.search(r"(\d+) passed", line)
                        if m: self._passed = int(m.group(1))
                        m = re.search(r"(\d+) failed", line)
                        if m: self._failed = int(m.group(1))
                        m = re.search(r"(\d+) skipped", line)
                        if m: self._skipped = int(m.group(1))
                        m = re.search(r"in ([\d.]+)s", line)
                        if m: self._exec_time = float(m.group(1))
                    else:
                        color = th["fg_console"]
                    self._runner_write(line, color)

                elif tag == "done":
                    xml_path = payload
                    self._exec_time = round(time.monotonic() - self._start_time, 1)
                    self._running = False
                    self._runner_proc = None
                    try:
                        self._progress.stop()
                        self._run_all_btn.config(state="normal")
                        self._run_sel_btn.config(state="normal")
                    except Exception:
                        pass
                    self._set_status("Completed")
                    self._runner_msg.set(
                        f"Done — {self._passed} passed / {self._failed} failed"
                        f" / {self._skipped} skipped  ({self._exec_time:.1f}s)")
                    self._update_cards()
                    # Generate dual-audience HTML report
                    self._generate_report(xml_path)

        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def _generate_report(self, xml_path: str):
        try:
            from src.reporting.report_generator import generate_report
            html_path = str(ROOT_DIR / "reports" / "report.html")
            generate_report(xml_path, html_path)
            self._log("Report generated: reports/report.html")
            self._refresh_reports()
        except Exception as exc:
            self._log(f"Report generation failed: {exc}")

    # ═════════════════════════════════════════════════════════════════════════
    # HELPERS
    # ═════════════════════════════════════════════════════════════════════════

    def _make_entry(self, parent, var, w=60, show=None):
        th = self._th
        kw = {"show": show} if show else {}
        return tk.Entry(parent, textvariable=var, font=FNT_LABEL,
                        bg=th["bg_input"], fg=th["fg"], insertbackground=th["fg"],
                        relief="flat", bd=0, width=w,
                        highlightthickness=1, highlightbackground=th["border"],
                        highlightcolor=th["accent"], **kw)

    def _make_btn(self, parent, text, cmd, bg, fg="#ffffff"):
        return tk.Button(parent, text=text, command=cmd, font=FNT_BTN,
                         bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                         relief="flat", cursor="hand2", padx=12, pady=5)

    def _con_write(self, console, text: str, color: str):
        console.config(state="normal")
        console.insert("end", text, color)
        console.tag_config(color, foreground=color)
        console.see("end")
        console.config(state="disabled")

    def _clear_console(self, console, history: list):
        history.clear()
        console.config(state="normal")
        console.delete("1.0", "end")
        console.config(state="disabled")

    def _set_status(self, text: str):
        self._sb_var.set(text)
        try:
            self._status_text.config(text=text)
            color_map = {"Running...": self._th["accent_warn"], "Detecting...": self._th["accent"],
                         "Completed": self._th["accent2"], "Error": self._th["accent_err"]}
            self._status_dot.config(fg=color_map.get(text, self._th["accent2"]))
        except Exception:
            pass

    def _log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        self._dash_history.append((line, self._th["fg_console"]))
        try:
            self._con_write(self._dash_log, line, self._th["fg_console"])
        except Exception:
            pass

    def _load_initial_data(self):
        try:
            from src.core.config_loader import ConfigLoader
            cfg = ConfigLoader()
            cfg.reload()
            self._project_url_var.set(cfg.base_url or "")
            self._frontend_url_var.set(cfg.base_url or "")
            self._backend_url_var.set(cfg.api_base_url or "")
            self._username_var.set(cfg.credentials.get("username", ""))
            self._password_var.set(cfg.credentials.get("password", ""))
        except Exception:
            pass
        env = _read_env()
        self._gemini_key_var.set(env.get("GEMINI_API_KEY", ""))

    def _on_close(self):
        if self._running and self._runner_proc:
            if messagebox.askyesno("Quit", "Tests are running. Stop and quit?", parent=self):
                self._stop_tests()
                self.after(500, self.destroy)
        else:
            self.destroy()


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    sys.path.insert(0, str(ROOT_DIR))
    app = IridiumApp()
    app.mainloop()

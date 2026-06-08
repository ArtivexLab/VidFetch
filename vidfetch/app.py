import os
import sys
import threading
import queue
import json
import time
import webbrowser
import tempfile
from typing import Optional, Dict, Any
from io import BytesIO

import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import requests

from vidfetch.utils import (
    APP_NAME, APP_VERSION, DATA_DIR, SETTINGS_FILE, HISTORY_FILE,
    ensure_data_dir, load_json, save_json, human_size, human_timedelta,
    check_ytdlp_update, get_ytdlp_version, DEFAULT_SETTINGS,
)
from vidfetch.worker import YTDLPWorker, import_yt_dlp
from vidfetch.ui import Snackbar, Card
from vidfetch.extractor import ThumbnailPanel
from vidfetch.i18n import get_i18n, SUPPORTED_LANGUAGES

THEME_FILE = os.path.join(os.path.dirname(__file__), "assets", "theme.json")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ensure_data_dir()

        self.settings = load_json(SETTINGS_FILE, dict(DEFAULT_SETTINGS))
        self.history = load_json(HISTORY_FILE, [])

        self._i18n = get_i18n(self.settings.get("language", "en"))
        self._ = self._i18n._

        self.download_threads: list[YTDLPWorker] = []
        self.stop_events: list[threading.Event] = []
        self.ui_events: "queue.Queue[dict]" = queue.Queue()
        self.preview_image_tk: Optional[ImageTk.PhotoImage] = None
        self.preview_image_raw: Optional[Image.Image] = None
        self._current_tab = "download"
        self._cookies_tried = False
        self._temp_cookies: Optional[str] = None

        ctk.set_default_color_theme(THEME_FILE)
        ctk.set_appearance_mode(self.settings.get("theme", "System"))

        self._setup_window()
        self._build_ui()
        self._apply_bindings()
        self._tick_ui_queue()
        self._check_updates()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _tr(self, key: str, **kwargs) -> str:
        return self._i18n._(key, **kwargs)

    def _setup_window(self):
        self.title(self._("app_version", version=APP_VERSION))
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        w = min(1280, int(screen_w * 0.88))
        h = min(820, int(screen_h * 0.88))
        x = (screen_w - w) // 2
        y = (screen_h - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(960, 680)

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._build_sidebar()
        self._build_main_area()

        self.snackbar = Snackbar(self)
        self._switch_tab("download")

    def _build_sidebar(self):
        sidebar = ctk.CTkScrollableFrame(self, width=260, corner_radius=0,
                                          fg_color=("#FFFFFF", "#0F172A"),
                                          scrollbar_button_color=("#CBD5E1", "#1E3A5F"),
                                          scrollbar_button_hover_color=("#94A3B8", "#2563EB"))
        sidebar.grid(row=0, column=0, sticky="nswe")
        self.sidebar = sidebar

        ctk.CTkLabel(
            sidebar, text=APP_NAME,
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=("#6366F1", "#818CF8")
        ).pack(pady=(16, 0))

        ctk.CTkLabel(
            sidebar, text=f"v{APP_VERSION}",
            font=ctk.CTkFont(size=10),
            text_color=("#94A3B8", "#64748B")
        ).pack()

        ctk.CTkFrame(sidebar, height=1,
                      fg_color=("#E2E8F0", "#1E2D4A")
                      ).pack(fill="x", padx=14, pady=(10, 8))

        icons = {
            "download": "\u2b07",
            "extract": "\U0001f5bc",
            "history": "\U0001f4cb",
            "settings": "\u2699\ufe0f",
        }

        self.nav_buttons = {}
        for key, name_key in [
            ("download", "download"),
            ("extract", "extract"),
            ("history", "history"),
            ("settings", "settings"),
        ]:
            btn = ctk.CTkButton(
                sidebar,
                text=f"  {icons[key]}   {self._(f'sidebar_{name_key}')}",
                anchor="w", font=ctk.CTkFont(size=13),
                height=38, corner_radius=8,
                fg_color="transparent",
                text_color=("#475569", "#94A3B8"),
                hover_color=("#E2E8F0", "#1A2744"),
                command=lambda k=key: self._switch_tab(k),
            )
            btn.pack(fill="x", padx=12, pady=(0, 4))
            self.nav_buttons[key] = btn

        ytdlp_ver = get_ytdlp_version()
        if ytdlp_ver is None:
            ytdlp_ver = self._("ytdlp_version")
        ctk.CTkLabel(
            sidebar, text=self._("sidebar_ytdlp", version=ytdlp_ver),
            font=ctk.CTkFont(size=10),
            text_color=("#94A3B8", "#475569")
        ).pack(pady=(8, 14), side="bottom")

    def _build_main_area(self):
        self.main_area = ctk.CTkFrame(self, corner_radius=0,
                                       fg_color=("#F0F2F5", "#0B1121"))
        self.main_area.grid(row=0, column=1, sticky="nswe", padx=0, pady=0)

        self.tab_frames = {}
        for tab in ("download", "extract", "history", "settings"):
            frame = ctk.CTkFrame(self.main_area, fg_color="transparent")
            self.tab_frames[tab] = frame

        self._build_download_tab()
        self._build_extract_tab()
        self._build_history_tab()
        self._build_settings_tab()

    def _rebuild_ui(self):
        self._i18n.set_language(self.settings.get("language", "en"))
        self.title(self._("app_version", version=APP_VERSION))
        for widget in self.main_area.winfo_children():
            widget.destroy()
        self.tab_frames.clear()
        self.option_menus.clear()
        self.settings_widgets.clear()
        self.extract_panel = None
        self._build_main_area()
        self._build_sidebar()
        self._switch_tab(self._current_tab)
        self.snackbar = Snackbar(self)

    def _build_download_tab(self):
        parent = self.tab_frames["download"]

        top_card = Card(parent)
        top_card.pack(fill="x", padx=20, pady=(20, 12))

        ctk.CTkLabel(
            top_card, text=f"\u2b07  {self._('download_title')}",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            top_card, text=self._("download_subtitle"),
            font=ctk.CTkFont(size=12), text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w", padx=20, pady=(0, 12))

        url_row = ctk.CTkFrame(top_card, fg_color="transparent")
        url_row.pack(fill="x", padx=20, pady=(0, 16))

        self.url_entry = ctk.CTkEntry(
            url_row, placeholder_text=self._("url_placeholder"),
            height=46, font=ctk.CTkFont(size=14)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.paste_btn = ctk.CTkButton(
            url_row, text=self._("paste_btn"), command=self._paste_from_clipboard,
            width=46, height=46, font=ctk.CTkFont(size=16),
            fg_color="#475569", hover_color="#334155"
        )
        self.paste_btn.pack(side="left", padx=(0, 8))

        self.fetch_btn = ctk.CTkButton(
            url_row, text=self._("analyze_btn"), command=self._fetch_info,
            height=46, font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#6366F1", hover_color="#4F46E5",
            text_color="#FFFFFF"
        )
        self.fetch_btn.pack(side="left")

        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = Card(body)
        left.grid(row=0, column=0, sticky="nswe", padx=(0, 8))

        self.thumb_container = ctk.CTkFrame(
            left, corner_radius=12, border_width=1,
            border_color=("#E2E8F0", "#1E2D4A"),
            height=220
        )
        self.thumb_container.pack(fill="x", padx=16, pady=(16, 8))
        self.thumb_container.pack_propagate(False)

        self.thumb_label = ctk.CTkLabel(
            self.thumb_container, text=self._("preview_empty"),
            font=ctk.CTkFont(size=14), text_color=("#94A3B8", "#64748B")
        )
        self.thumb_label.pack(expand=True, fill="both")

        info_frame = ctk.CTkFrame(left, fg_color="transparent")
        info_frame.pack(fill="x", padx=16, pady=(0, 16))

        for info_key, attr in [
            ("info_title", "title_label"),
            ("info_duration", "duration_label"),
            ("info_platform", "source_label")
        ]:
            row = ctk.CTkFrame(info_frame, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(
                row, text=f"{self._(info_key)}:", font=ctk.CTkFont(size=12, weight="bold"),
                width=60
            ).pack(side="left")
            label = ctk.CTkLabel(row, text="-", font=ctk.CTkFont(size=12),
                                 anchor="w", justify="left")
            label.pack(side="left", fill="x", expand=True)
            setattr(self, attr, label)

        right = Card(body)
        right.grid(row=0, column=1, sticky="nswe", padx=(8, 0))

        ctk.CTkLabel(right, text=self._("options_title"),
                     font=ctk.CTkFont(size=16, weight="bold")
                     ).pack(anchor="w", padx=16, pady=(16, 12))

        fields = [
            ("options_format", "format_var", self.settings.get("last_format", "MP4"),
             ["MP4", "MP3", "WebM"]),
            ("options_quality", "quality_var", self.settings.get("last_quality", "Best"),
             ["Best", "1080p", "720p", "480p", "Audio best"]),
        ]
        self.option_menus = {}
        for label_key, attr, default, values in fields:
            row = ctk.CTkFrame(right, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=4)
            ctk.CTkLabel(
                row, text=self._(label_key), font=ctk.CTkFont(size=12, weight="bold"),
                width=60
            ).pack(side="left")
            var = ctk.StringVar(value=default)
            setattr(self, attr, var)
            menu = ctk.CTkOptionMenu(row, variable=var, values=values,
                                       font=ctk.CTkFont(size=12), height=32)
            menu.pack(side="left", fill="x", expand=True)
            self.option_menus[attr] = menu

        out_row = ctk.CTkFrame(right, fg_color="transparent")
        out_row.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(
            out_row, text=self._("options_folder") + ":",
            font=ctk.CTkFont(size=12, weight="bold"), width=60
        ).pack(side="left")
        self.out_dir_var = ctk.StringVar(value=self.settings.get("output_dir", ""))
        self.out_dir_entry = ctk.CTkEntry(out_row, textvariable=self.out_dir_var,
                                           font=ctk.CTkFont(size=11))
        self.out_dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(out_row, text="\U0001f4c1", command=self._choose_dir,
                     width=36, height=32, font=ctk.CTkFont(size=14)).pack(side="left")

        btn_card = Card(right)
        btn_card.pack(fill="x", padx=16, pady=(12, 8))

        self.download_btn = ctk.CTkButton(
            btn_card, text=self._("download_btn"), command=self._start_download,
            height=48, font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#059669", hover_color="#047857",
            text_color="#FFFFFF"
        )
        self.download_btn.pack(fill="x", pady=(8, 4))

        self.cancel_btn = ctk.CTkButton(
            btn_card, text=self._("cancel_btn"), command=self._cancel_download,
            height=38, fg_color="#DC2626", hover_color="#B91C1C",
            state="disabled", font=ctk.CTkFont(size=13),
            text_color="#FFFFFF"
        )
        self.cancel_btn.pack(fill="x", pady=(0, 8))

        prog_card = Card(right)
        prog_card.pack(fill="x", padx=16, pady=(0, 16))

        self.progress = ctk.CTkProgressBar(prog_card, height=10, border_width=0,
                                            progress_color="#818CF8",
                                            fg_color="#E2E8F0")
        self.progress.set(0)
        self.progress.pack(fill="x", padx=12, pady=(12, 4))

        self.status_label = ctk.CTkLabel(
            prog_card, text=self._("status_ready"), font=ctk.CTkFont(size=12)
        )
        self.status_label.pack(fill="x", padx=12, pady=(0, 12))

    def _build_extract_tab(self):
        parent = self.tab_frames["extract"]
        self.extract_panel = ThumbnailPanel(parent, self)
        self.extract_panel.pack(fill="both", expand=True, padx=20, pady=20)

    def _build_history_tab(self):
        parent = self.tab_frames["history"]

        card = Card(parent)
        card.pack(fill="both", expand=True, padx=20, pady=20)

        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 12))

        ctk.CTkLabel(header, text=self._("history_title"),
                     font=ctk.CTkFont(size=18, weight="bold")
                     ).pack(side="left")

        self.clear_hist_btn = ctk.CTkButton(
            header, text=self._("history_clear_btn"), command=self._clear_history,
            height=32, width=100, fg_color="#DC2626", hover_color="#B91C1C",
            font=ctk.CTkFont(size=11), text_color="#FFFFFF"
        )
        self.clear_hist_btn.pack(side="right")

        self.history_box = ctk.CTkTextbox(
            card, font=ctk.CTkFont(size=12),
            corner_radius=12, border_width=1,
            border_color=("#D0D5DC", "#2A2D35")
        )
        self.history_box.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self._refresh_history_box()

    def _build_settings_tab(self):
        parent = self.tab_frames["settings"]

        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            scroll, text=self._("settings_title"),
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(anchor="w", pady=(0, 16))

        sections = [
            ("settings_section_display", [
                ("settings_theme", "theme", ["Light", "Dark", "System"]),
                ("settings_language", "language",
                 [("English", "en"), ("العربية", "ar"), ("Français", "fr")]),
            ]),
            ("settings_section_download", [
                ("settings_default_format", "default_format", ["MP4", "MP3", "WebM"]),
                ("settings_default_quality", "default_quality",
                 ["Best", "1080p", "720p", "480p", "Audio best"]),
                ("settings_concurrent", "max_concurrent", ["1", "2", "3"]),
            ]),
            ("settings_section_files", [
                ("settings_cookies", "use_cookies", None),
                ("settings_cookies_path", "cookies_file_path", None),
            ]),
            ("settings_section_advanced", [
                ("settings_user_agent", "custom_ua", []),
            ]),
        ]

        self.settings_widgets = {}
        for section_title_key, items in sections:
            section_card = Card(scroll)
            section_card.pack(fill="x", pady=(0, 16))

            ctk.CTkLabel(
                section_card, text=self._(section_title_key),
                font=ctk.CTkFont(size=15, weight="bold")
            ).pack(anchor="w", padx=20, pady=(12, 8))

            for label_key, key, values in items:
                row = ctk.CTkFrame(section_card, fg_color="transparent")
                row.pack(fill="x", padx=20, pady=4)

                ctk.CTkLabel(
                    row, text=self._(label_key),
                    font=ctk.CTkFont(size=13), width=160, anchor="w"
                ).pack(side="left")

                if key == "custom_ua":
                    var = ctk.StringVar(value=self.settings.get("custom_ua", ""))
                    entry = ctk.CTkEntry(row, textvariable=var,
                                          font=ctk.CTkFont(size=11), height=32)
                    entry.pack(side="left", fill="x", expand=True)
                    self.settings_widgets[f"entry_{key}"] = ("custom_ua", var, "entry")

                elif key == "use_cookies":
                    cookie_row = ctk.CTkFrame(row, fg_color="transparent")
                    cookie_row.pack(side="left", fill="x", expand=True)

                    var_on = ctk.BooleanVar(value=self.settings.get("use_cookies", False))
                    toggle = ctk.CTkSwitch(cookie_row, text="", variable=var_on,
                                            font=ctk.CTkFont(size=12), height=28)
                    toggle.pack(side="left", padx=(0, 8))
                    self.settings_widgets[f"switch_{key}"] = ("use_cookies", var_on, "switch")

                    cookie_path_var = ctk.StringVar(
                        value=self.settings.get("cookies_file", ""))
                    self._cookie_path_var = cookie_path_var
                    path_entry = ctk.CTkEntry(cookie_row, textvariable=cookie_path_var,
                                               font=ctk.CTkFont(size=10), height=28)
                    path_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

                    ctk.CTkButton(
                        cookie_row, text="\U0001f4c1", command=self._browse_cookies,
                        width=28, height=28, font=ctk.CTkFont(size=12)
                    ).pack(side="left")

                    extract_btn = ctk.CTkButton(
                        row, text=self._("settings_extract_cookies"),
                        command=self._extract_cookies, height=28,
                        font=ctk.CTkFont(size=11), fg_color="#6366F1",
                        hover_color="#4F46E5", text_color="#FFFFFF",
                        corner_radius=8
                    )
                    extract_btn.pack(side="right", padx=(8, 0))

                elif key == "language":
                    lang_frame_inner = ctk.CTkFrame(row, fg_color="transparent")
                    lang_frame_inner.pack(side="left", fill="x", expand=True)
                    self._lang_var = ctk.StringVar(value=self.settings.get("language", "en"))
                    for display, code in values:
                        ctk.CTkRadioButton(
                            lang_frame_inner, text=display, variable=self._lang_var,
                            value=code, font=ctk.CTkFont(size=12),
                            command=lambda: self._preview_lang_change()
                        ).pack(side="left", padx=(0, 12))

                elif key == "cookies_file_path":
                    pass

                else:
                    if isinstance(values, list) and len(values) > 0:
                        var = ctk.StringVar(value=str(self.settings.get(
                            key.replace("default_", "last_"), values[0])))
                        menu = ctk.CTkOptionMenu(row, variable=var, values=values,
                                                  font=ctk.CTkFont(size=12), height=32)
                        menu.pack(side="left", fill="x", expand=True)
                        self.settings_widgets[f"menu_{key}"] = (key, var, "menu")

        save_card = Card(scroll)
        save_card.pack(fill="x", pady=(0, 16))

        self.save_settings_btn = ctk.CTkButton(
            save_card, text=self._("settings_save_btn"),
            command=self._save_settings,
            height=46, font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#6366F1", hover_color="#4F46E5",
            text_color="#FFFFFF"
        )
        self.save_settings_btn.pack(padx=20, pady=16)

    def _preview_lang_change(self):
        self.snackbar.show(self._("snackbar_settings_saved"))

    def _switch_tab(self, tab: str):
        self._current_tab = tab
        for key, frame in self.tab_frames.items():
            if key == tab:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for key, btn in self.nav_buttons.items():
            if key == tab:
                btn.configure(fg_color=("#F1F5F9", "#1A2744"),
                              text_color=("#6366F1", "#818CF8"))
            else:
                btn.configure(fg_color="transparent",
                              text_color=("#475569", "#94A3B8"))

    def _apply_bindings(self):
        self.bind("<Return>", lambda e: self._fetch_info())
        self.bind("<Control-Return>", lambda e: self._start_download())
        self.bind("<Control-v>", lambda e: self._paste_from_clipboard())
        self._enable_drag_drop()

    def _enable_drag_drop(self):
        try:
            from tkinterdnd2 import TkinterDnD
            TkinterDnD.TkinterDnD(self)
            self.drop_target_register("*")
            self.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass

    def _on_drop(self, event):
        data = event.data
        if data:
            data = data.strip("{}").strip()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, data)
            self._fetch_info()

    def _tick_ui_queue(self):
        if not getattr(self, "_running", True):
            return
        try:
            while True:
                msg = self.ui_events.get_nowait()
                self._handle_worker_event(msg)
        except queue.Empty:
            pass
        self.after(100, self._tick_ui_queue)

    def _on_close(self):
        for se in self.stop_events:
            se.set()
        self.stop_events.clear()
        self._running = False
        self._clean_temp_cookies()
        self.destroy()

    def _check_updates(self):
        def check():
            if check_ytdlp_update():
                self.after(0, lambda: self.snackbar.show(
                    self._("snackbar_update_available"), duration=5000))
        threading.Thread(target=check, daemon=True).start()

    def _handle_worker_event(self, msg: dict):
        t = msg.get("type")
        if t == "progress":
            percent = float(msg.get("percent") or 0.0)
            self.progress.set(percent / 100.0)
            downloaded = msg.get("downloaded")
            total = msg.get("total")
            speed = msg.get("speed")
            eta = msg.get("eta")
            parts = [
                f"{percent:.1f}%",
                f"{human_size(downloaded)}/{human_size(total)}",
            ]
            if speed:
                parts.append(f"{human_size(speed)}/s")
            if eta is not None:
                parts.append(f"ETA {human_timedelta(eta)}")
            self.status_label.configure(text=" • ".join(parts))

        elif t == "done":
            self.download_btn.configure(state="normal")
            self.cancel_btn.configure(state="disabled")
            self.download_threads = [t for t in self.download_threads if t.is_alive()]
            if msg.get("success"):
                self.progress.set(1.0)
                self.status_label.configure(text=self._("status_done"))
                entry = {
                    "url": self.url_entry.get().strip(),
                    "dir": self.out_dir_var.get(),
                    "format": self.format_var.get(),
                    "quality": self.quality_var.get(),
                    "time": int(time.time()),
                }
                self._clean_temp_cookies()
                self.history.insert(0, entry)
                save_json(HISTORY_FILE, self.history[:200])
                self._refresh_history_box()
                self.snackbar.show(self._("snackbar_done"))
            else:
                err = msg.get("error", "")
                if any(kw in err for kw in ("Sign in", "bot", "confirm you")):
                    if not self._cookies_tried and not self._has_valid_cookies():
                        self._cookies_tried = True
                        url = self.url_entry.get().strip()
                        if url:
                            self._try_auto_cookies(url)
                            return
                self.status_label.configure(text=self._("status_error"))
                self.snackbar.show(
                    self._("snackbar_error", error=err[:40]),
                    success=False
                )

    def _paste_from_clipboard(self):
        try:
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, self.clipboard_get())
        except Exception:
            pass

    def _choose_dir(self):
        d = filedialog.askdirectory(
            initialdir=self.out_dir_var.get() or os.path.expanduser("~"))
        if d:
            self.out_dir_var.set(d)
            self.settings["output_dir"] = d
            save_json(SETTINGS_FILE, self.settings)

    def _browse_cookies(self):
        f = filedialog.askopenfilename(
            title=self._("msg_cookies_title"),
            filetypes=[
                (self._("msg_cookies_type"), "*.txt"),
                (self._("msg_all_files"), "*.*"),
            ]
        )
        if f:
            self._cookie_path_var.set(f)
            if "switch_use_cookies" in self.settings_widgets:
                self.settings_widgets["switch_use_cookies"][1].set(True)
            self.settings["cookies_file"] = f
            self.settings["use_cookies"] = True
            from vidfetch.utils import save_json, SETTINGS_FILE
            save_json(SETTINGS_FILE, self.settings)

    def _extract_cookies(self):
        self.snackbar.show(self._("extracting_cookies"), duration=2000)

        def extract():
            try:
                from vidfetch.utils import extract_cookies_from_browser as _extract
                success, path_or_err = _extract("chrome")
                if not success:
                    success, path_or_err = _extract("firefox")
                if not success:
                    success, path_or_err = _extract("brave")
                if not success:
                    success, path_or_err = _extract("chromium")

                if success:
                    self.after(0, lambda: self._on_cookies_extracted(path_or_err))
                else:
                    self.after(0, lambda: self.snackbar.show(
                        self._("extract_cookies_fail"), success=False, duration=4000))
            except Exception as e:
                self.after(0, lambda: self.snackbar.show(
                    str(e)[:50], success=False, duration=4000))

        threading.Thread(target=extract, daemon=True).start()

    def _on_cookies_extracted(self, path: str):
        self._clean_temp_cookies()
        self._temp_cookies = path
        self.snackbar.show(self._("extract_cookies_done"), duration=3000)

    def _fetch_info(self):
        url = self.url_entry.get().strip()
        if not url:
            self.snackbar.show(self._("msg_no_url"), success=False)
            return
        self._cookies_tried = False
        self._clean_temp_cookies()
        self.status_label.configure(text=self._("status_analyzing"))
        self.preview_image_tk = None
        self.thumb_label.configure(text=self._("preview_loading"), image=None)
        threading.Thread(target=self._fetch_info_bg, args=(url,), daemon=True).start()

    def _fetch_info_bg(self, url: str):
        try:
            ytdlp = import_yt_dlp()
            opts = self._build_ydl_opts()
            cookies_path = self._temp_cookies or (
                self.settings.get("cookies_file", "") if self.settings.get("use_cookies") else ""
            )
            if cookies_path and os.path.isfile(cookies_path):
                opts["cookiefile"] = cookies_path

            with ytdlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            title = info.get("title") or "-"
            duration = info.get("duration")
            site = info.get("extractor_key", info.get("webpage_url_domain", ""))
            thumb_url = None
            if info.get("thumbnail"):
                thumb_url = info.get("thumbnail")
            elif isinstance(info.get("thumbnails"), list) and info["thumbnails"]:
                thumb_url = info["thumbnails"][-1].get("url")
            self.after(0, lambda: self._update_preview(title, duration, thumb_url, site))
        except Exception as e:
            err_str = str(e)
            if any(kw in err_str for kw in ("Sign in", "bot", "confirm you")):
                if not self._cookies_tried and not self._has_valid_cookies():
                    self._cookies_tried = True
                    self._try_auto_cookies(url)
                else:
                    self.after(0, lambda: self.snackbar.show(
                        self._("snackbar_needs_cookies"), success=False, duration=6000))
                    self.after(0, lambda: self.status_label.configure(
                        text=self._("status_analyze_fail")))
            else:
                self.after(0, lambda: self.snackbar.show(
                    self._("snackbar_error", error=err_str[:40]), success=False))
                self.after(0, lambda: self.status_label.configure(
                    text=self._("status_analyze_fail")))

    def _clean_temp_cookies(self):
        if self._temp_cookies and os.path.isfile(self._temp_cookies):
            try:
                os.unlink(self._temp_cookies)
            except Exception:
                pass
        self._temp_cookies = None

    def _has_valid_cookies(self) -> bool:
        path = self._temp_cookies or (
            self.settings.get("cookies_file", "") if self.settings.get("use_cookies") else ""
        )
        return bool(path and os.path.isfile(path) and
                    os.path.getsize(path) > 100)

    def _build_ydl_opts(self) -> dict:
        return {
            "quiet": True, "no_warnings": True,
            "noplaylist": True, "skip_download": True,
            "http_headers": {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            },
        }

    def _try_auto_cookies(self, url: str):
        self.after(0, lambda: self.status_label.configure(
            text=self._("extracting_cookies")))
        self.after(0, lambda: self.snackbar.show(
            self._("extracting_cookies"), duration=3000))

        def extract():
            try:
                from vidfetch.utils import auto_extract_cookies
                fd, path = tempfile.mkstemp(suffix=".txt", prefix="vidfetch_cookies_")
                os.close(fd)
                success, val = auto_extract_cookies(path)
                if success:
                    self.after(0, lambda: self._on_cookies_extracted(path))
                    self.after(0, lambda: self._fetch_info_retry(url))
                else:
                    try:
                        os.unlink(path)
                    except Exception:
                        pass
                    self.after(0, lambda: self.snackbar.show(
                        self._("extract_cookies_fail"), success=False, duration=5000))
                    self.after(0, lambda: self.status_label.configure(
                        text=self._("status_analyze_fail")))
            except Exception as ex:
                self.after(0, lambda: self.snackbar.show(
                    str(ex)[:50], success=False, duration=4000))
                self.after(0, lambda: self.status_label.configure(
                    text=self._("status_analyze_fail")))

        threading.Thread(target=extract, daemon=True).start()

    def _fetch_info_retry(self, url: str):
        self.after(200, lambda: self.status_label.configure(
            text=self._("status_analyzing")))
        threading.Thread(target=self._fetch_info_bg, args=(url,), daemon=True).start()

    def _update_preview(self, title: str, duration: Optional[int],
                        thumb_url: Optional[str], site: str = ""):
        self.title_label.configure(text=title if title else "-")
        self.duration_label.configure(text=human_timedelta(duration))
        self.source_label.configure(text=site if site else "-")
        self.status_label.configure(text=self._("status_done"))
        if thumb_url:
            threading.Thread(target=self._download_thumbnail,
                           args=(thumb_url,), daemon=True).start()
        else:
            self.thumb_label.configure(text=self._("preview_empty"), image=None)
            self.preview_image_tk = None

    def _download_thumbnail(self, url: str):
        try:
            r = requests.get(url, timeout=12,
                             headers={"User-Agent": "VidFetch/2.0"})
            r.raise_for_status()
            img = Image.open(BytesIO(r.content))

            max_w, max_h = 480, 270
            im2 = img.copy()
            im2.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            self.preview_image_raw = im2
            self.preview_image_tk = ImageTk.PhotoImage(im2)

            def apply():
                self.thumb_label.configure(text="", image=self.preview_image_tk)
            self.after(0, apply)
        except Exception:
            self.after(0, lambda: self.thumb_label.configure(
                text=self._("preview_unavailable"), image=None))

    def _start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            self.snackbar.show(self._("msg_no_url"), success=False)
            return
        out_dir = self.out_dir_var.get().strip()
        if not out_dir:
            self.snackbar.show(self._("msg_no_folder"), success=False)
            return
        if not os.path.isdir(out_dir):
            try:
                os.makedirs(out_dir, exist_ok=True)
            except Exception:
                self.snackbar.show(self._("msg_folder_create_fail"), success=False)
                return

        fmt = self.format_var.get()
        quality = self.quality_var.get()
        only_audio = (fmt == "MP3") or (quality == "Audio best")

        self.progress.set(0)
        self.status_label.configure(text=self._("status_downloading"))
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")

        stop_event = threading.Event()
        self.stop_events.append(stop_event)

        self.settings["last_format"] = fmt
        self.settings["last_quality"] = quality
        self.settings["output_dir"] = out_dir
        save_json(SETTINGS_FILE, self.settings)

        cookies_file = self._temp_cookies or (
            self.settings.get("cookies_file", "") if self.settings.get("use_cookies") else ""
        )
        worker = YTDLPWorker(
            url=url, out_dir=out_dir,
            format_selector=fmt, quality=quality,
            only_audio=only_audio,
            ui_events=self.ui_events, stop_event=stop_event,
            cookies_file=cookies_file,
            custom_ua=self.settings.get("custom_ua", ""),
            enable_playlist=self.settings.get("enable_playlist", False),
        )
        self.download_threads.append(worker)
        worker.start()

    def _cancel_download(self):
        for se in self.stop_events:
            se.set()
        self.stop_events.clear()
        self.download_threads = [t for t in self.download_threads if t.is_alive()]
        self.download_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self.status_label.configure(text=self._("status_cancelled"))

    def _refresh_history_box(self):
        self.history_box.configure(state="normal")
        self.history_box.delete("1.0", "end")
        if not self.history:
            self.history_box.insert("1.0", self._("history_empty"))
        else:
            for h in self.history[:50]:
                ts = time.strftime("%Y-%m-%d %H:%M:%S",
                                    time.localtime(h.get("time", 0)))
                self.history_box.insert("end",
                    f"[{ts}] {h.get('url','?')}  \u2192  "
                    f"{h.get('format','?')} {h.get('quality','?')}  "
                    f"@ {h.get('dir','')}\n")
        self.history_box.configure(state="disabled")

    def _clear_history(self):
        if messagebox.askyesno(self._("msg_confirm_clear"),
                               self._("msg_confirm_clear_body")):
            self.history = []
            save_json(HISTORY_FILE, self.history)
            self._refresh_history_box()
            self.snackbar.show(self._("snackbar_clear"))

    def _save_settings(self):
        lang_changed = False
        for key, var, wtype in self.settings_widgets.values():
            if wtype == "menu":
                target_key = key.replace("default_", "last_")
                self.settings[target_key] = var.get()
            elif wtype == "switch":
                self.settings[key] = var.get()
            elif wtype == "entry":
                self.settings[key] = var.get()

        if hasattr(self, "_lang_var"):
            new_lang = self._lang_var.get()
            if new_lang != self.settings.get("language"):
                self.settings["language"] = new_lang
                lang_changed = True

        self.settings["cookies_file"] = self._cookie_path_var.get()

        save_json(SETTINGS_FILE, self.settings)

        ctk.set_appearance_mode(self.settings.get("theme", "System"))

        self.out_dir_var.set(self.settings.get("output_dir", ""))
        self.format_var.set(self.settings.get("last_format", "MP4"))
        self.quality_var.set(self.settings.get("last_quality", "Best"))

        if lang_changed:
            self._rebuild_ui()
            self.snackbar = Snackbar(self)
        self.snackbar.show(self._("snackbar_settings_saved"))


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()

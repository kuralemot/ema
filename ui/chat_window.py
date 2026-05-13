"""Main chat window for EMA — Empathetic Messaging Assistant."""

import threading
import queue
import sys
import os

import customtkinter as ctk
import tkinter as tk
from tkinter import END, WORD

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import config as cfg_module
import logger as log
from personality import SYSTEM_PROMPT, OPENING_MESSAGE, get_proactive_nudge

# ── colour palette ──────────────────────────────────────────────────────────
C = {
    "bg":        "#1a1a2e",
    "topbar":    "#0f3460",
    "chat_bg":   "#16213e",
    "input_bg":  "#0f3460",
    "accent":    "#e94560",
    "purple":    "#533483",
    "ema_fg":    "#dde3f0",
    "user_fg":   "#ffffff",
    "nudge_fg":  "#e9c46a",
    "muted":     "#7a7a9a",
    "green":     "#4ade80",
    "red":       "#f87171",
    "thinking":  "#7a7a9a",
    "scrollbar": "#2a2a4e",
}

FONT       = ("Segoe UI", 12)
FONT_NAME  = ("Segoe UI", 10, "bold")
FONT_SMALL = ("Segoe UI", 9)
FONT_MONO  = ("Consolas", 11)


class ChatWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.title("EMA — Empathetic Messaging Assistant")
        self.geometry("820x660")
        self.minsize(600, 480)
        self.configure(fg_color=C["bg"])

        # ── state ──────────────────────────────────────────────────────
        self.cfg     = cfg_module.load()
        self.history : list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.backend = None

        self._idle_timer   : threading.Timer | None = None
        self._streaming    : bool = False
        self._bubble_open  : bool = False   # True while we are mid-stream bubble
        self._token_queue  : queue.Queue = queue.Queue()
        self._response_buf : list[str]   = []   # accumulates current stream (instance var!)

        # ── build UI then load backend ──────────────────────────────────
        self._build_ui()
        self._reload_backend()
        self.after(400, self._show_opening)

    # ═══════════════════════════════════════════════════════ UI BUILD ══

    def _build_ui(self):
        # ── 1. Top bar ─────────────────────────────────────────────────
        topbar = ctk.CTkFrame(self, height=50, fg_color=C["topbar"], corner_radius=0)
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)

        ctk.CTkLabel(topbar, text="💬  EMA",
                     font=("Segoe UI", 15, "bold"),
                     text_color=C["accent"]).pack(side="left", padx=14)
        ctk.CTkLabel(topbar, text="Empathetic Messaging Assistant",
                     font=FONT_SMALL, text_color=C["muted"]).pack(side="left")

        ctk.CTkButton(topbar, text="⚙", width=36, height=30, corner_radius=6,
                      fg_color=C["bg"], hover_color=C["purple"],
                      command=self._open_settings).pack(side="right", padx=10, pady=10)

        self.status_lbl = ctk.CTkLabel(topbar, text="", font=FONT_SMALL,
                                        text_color=C["muted"])
        self.status_lbl.pack(side="right", padx=6)

        # ── 2. Input area (packed BEFORE chat so it is never pushed off) ─
        input_outer = ctk.CTkFrame(self, height=74, fg_color=C["topbar"], corner_radius=0)
        input_outer.pack(side="bottom", fill="x")
        input_outer.pack_propagate(False)

        self.input_box = ctk.CTkEntry(
            input_outer,
            placeholder_text="Type a message… (Enter to send)",
            fg_color=C["input_bg"],
            text_color=C["user_fg"],
            placeholder_text_color=C["muted"],
            border_color=C["purple"],
            border_width=1,
            corner_radius=10,
            font=FONT,
            height=42,
        )
        self.input_box.pack(side="left", fill="x", expand=True, padx=(14, 8), pady=16)
        self.input_box.bind("<Return>",       self._on_enter)
        self.input_box.bind("<Shift-Return>", lambda e: "break")  # swallow shift-enter

        self.send_btn = ctk.CTkButton(
            input_outer,
            text="Send ➤",
            width=96, height=42,
            fg_color=C["accent"],
            hover_color="#c73652",
            corner_radius=10,
            font=("Segoe UI", 12, "bold"),
            command=self._on_send,
        )
        self.send_btn.pack(side="right", padx=(0, 14), pady=16)

        # ── 3. Chat area (fills remaining space) ──────────────────────
        chat_frame = ctk.CTkFrame(self, fg_color=C["chat_bg"], corner_radius=0)
        chat_frame.pack(side="top", fill="both", expand=True)

        self.chat = tk.Text(
            chat_frame,
            wrap=WORD,
            state="disabled",
            bg=C["chat_bg"],
            fg=C["ema_fg"],
            font=FONT,
            relief="flat",
            padx=16, pady=14,
            cursor="arrow",
            selectbackground=C["purple"],
            spacing1=2, spacing3=6,
            borderwidth=0,
            highlightthickness=0,
        )
        sb = ctk.CTkScrollbar(chat_frame, command=self.chat.yview,
                               fg_color=C["chat_bg"], button_color=C["scrollbar"])
        self.chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.chat.pack(fill="both", expand=True)

        # text tags
        self.chat.tag_configure("ema_name",   foreground=C["accent"],   font=FONT_NAME)
        self.chat.tag_configure("user_name",  foreground="#a78bfa",      font=FONT_NAME)
        self.chat.tag_configure("ema_msg",    foreground=C["ema_fg"],    font=FONT)
        self.chat.tag_configure("user_msg",   foreground=C["user_fg"],   font=FONT)
        self.chat.tag_configure("nudge",      foreground=C["nudge_fg"],  font=("Segoe UI", 12, "italic"))
        self.chat.tag_configure("thinking",   foreground=C["thinking"],  font=("Segoe UI", 11, "italic"))
        self.chat.tag_configure("gap",        font=("Segoe UI", 3))

    # ══════════════════════════════════════════════════════ BACKEND ════

    def _reload_backend(self):
        try:
            self.backend = cfg_module.build_backend(self.cfg)
            label = self.cfg["backend"]
            self._set_status(f"● {label}", C["green"])
            log.system(f"Backend loaded: {label}")
        except Exception as e:
            self.backend = None
            self._set_status("⚠ No backend", C["red"])
            log.error("Backend load failed", e)

    def _set_status(self, text: str, color: str = "#888"):
        self.status_lbl.configure(text=text, text_color=color)

    # ══════════════════════════════════════════════════════ GREETING ═══

    def _show_opening(self):
        """Show a fixed warm greeting — no LLM call needed on cold start."""
        self._insert_ema_block(OPENING_MESSAGE)
        self.history.append({"role": "assistant", "content": OPENING_MESSAGE})
        log.ema_said(OPENING_MESSAGE)
        self._reset_idle_timer()
        self.input_box.focus()

    # ══════════════════════════════════════════════════════ USER INPUT ═

    def _on_enter(self, event):
        self._on_send()
        return "break"

    def _on_send(self):
        if self._streaming:
            return
        text = self.input_box.get().strip()
        if not text:
            return

        self.input_box.delete(0, END)
        self._cancel_idle_timer()

        # Show user bubble
        self._insert_user_block(text)
        self.history.append({"role": "user", "content": text})
        log.user_said(text)

        # Ask EMA
        self._start_stream()

    # ══════════════════════════════════════════════════════ STREAMING ══

    def _start_stream(self):
        if self.backend is None:
            self._insert_ema_block("(No backend configured — open ⚙ Settings to add one)", nudge=True)
            return

        self._streaming   = True
        self._bubble_open = False
        self._response_buf.clear()
        self.send_btn.configure(state="disabled")

        self._insert_thinking()
        threading.Thread(target=self._stream_worker, daemon=True).start()
        self.after(25, self._drain_queue)

    def _stream_worker(self):
        try:
            for token in self.backend.stream_chat(self.history):
                self._token_queue.put(("token", token))
        except Exception as e:
            self._token_queue.put(("error", str(e)))
        self._token_queue.put(("done", None))

    def _drain_queue(self):
        """Called on main thread every 25 ms; drains the token queue."""
        try:
            while True:
                kind, value = self._token_queue.get_nowait()

                if kind == "token":
                    if not self._bubble_open:
                        self._remove_thinking()
                        self._open_ema_bubble()   # write "EMA\n" once
                        self._bubble_open = True
                    self._append_token(value)
                    self._response_buf.append(value)

                elif kind == "error":
                    self._remove_thinking()
                    msg = f"⚠ Error: {value}"
                    self._insert_ema_block(msg, nudge=True)
                    log.error(f"Stream error: {value}")
                    self._finish_stream(None)
                    return

                elif kind == "done":
                    full = "".join(self._response_buf)
                    self._close_ema_bubble()
                    self._finish_stream(full)
                    return

        except queue.Empty:
            pass

        self.after(25, self._drain_queue)

    def _finish_stream(self, response: str | None):
        if response:
            self.history.append({"role": "assistant", "content": response})
            log.ema_said(response)
        self._streaming   = False
        self._bubble_open = False
        self.send_btn.configure(state="normal")
        self.input_box.focus()
        self._reset_idle_timer()

    # ══════════════════════════════════════════════════ CHAT HELPERS ═══

    def _chat_write(self, text: str, tag: str = ""):
        """Write to chat widget (must be called on main thread)."""
        self.chat.configure(state="normal")
        if tag:
            self.chat.insert(END, text, tag)
        else:
            self.chat.insert(END, text)
        self.chat.configure(state="disabled")
        self.chat.see(END)

    # ── thinking indicator ─────────────────────────────────────────────
    def _insert_thinking(self):
        self._chat_write("\n")
        self._chat_write("EMA\n", "ema_name")
        self._chat_write("thinking…", "thinking")
        self._thinking_mark = self.chat.index("end-1c linestart")

    def _remove_thinking(self):
        """Delete the 'thinking…' line and its name header."""
        self.chat.configure(state="normal")
        content = self.chat.get("1.0", END)
        idx = content.rfind("\nEMA\nthinking…")
        if idx >= 0:
            line_no = content[:idx].count("\n") + 1
            self.chat.delete(f"{line_no}.0", END)
        self.chat.configure(state="disabled")

    # ── streaming bubble ────────────────────────────────────────────────
    def _open_ema_bubble(self):
        """Write the 'EMA' name header exactly once before streaming tokens."""
        self._chat_write("\n")
        self._chat_write("EMA\n", "ema_name")

    def _append_token(self, token: str):
        self._chat_write(token, "ema_msg")

    def _close_ema_bubble(self):
        self._chat_write("\n", "gap")

    # ── static message blocks ───────────────────────────────────────────
    def _insert_ema_block(self, text: str, nudge: bool = False):
        tag = "nudge" if nudge else "ema_msg"
        self._chat_write("\n")
        self._chat_write("EMA\n", "ema_name")
        self._chat_write(text, tag)
        self._chat_write("\n", "gap")

    def _insert_user_block(self, text: str):
        self._chat_write("\n")
        self._chat_write("You\n", "user_name")
        self._chat_write(text, "user_msg")
        self._chat_write("\n", "gap")

    # ════════════════════════════════════════════════════ IDLE TIMER ═══

    def _reset_idle_timer(self):
        self._cancel_idle_timer()
        timeout = self.cfg.get("idle_timeout", 45)
        self._idle_timer = threading.Timer(timeout, self._on_idle)
        self._idle_timer.daemon = True
        self._idle_timer.start()
        log.system(f"Idle timer reset ({timeout}s)")

    def _cancel_idle_timer(self):
        if self._idle_timer:
            self._idle_timer.cancel()
            self._idle_timer = None

    def _on_idle(self):
        """Background thread fires this; schedule nudge on main thread."""
        if not self._streaming:
            nudge = get_proactive_nudge()
            self.after(0, lambda n=nudge: self._send_nudge(n))

    def _send_nudge(self, nudge: str):
        if self._streaming:
            return
        log.system("Idle nudge sent")
        self._insert_ema_block(nudge, nudge=True)
        self.history.append({"role": "assistant", "content": nudge})
        log.ema_said(nudge)
        self._reset_idle_timer()

    # ════════════════════════════════════════════════════ SETTINGS ══════

    def _open_settings(self):
        from ui.settings_dialog import SettingsDialog
        SettingsDialog(self, self.cfg, on_save=self._on_settings_saved)

    def _on_settings_saved(self, new_cfg: dict):
        self.cfg = new_cfg
        self._reload_backend()

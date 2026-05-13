"""Settings dialog — lets user change backend, models, hosts, idle timeout.
API keys are saved back to .env (never to config.json).
"""

import customtkinter as ctk
from tkinter import messagebox
import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import config as cfg_module

# Map backend-name → env var names for each editable field
_ENV_MAP = {
    "Claude (Anthropic)": {
        "api_key": "ANTHROPIC_API_KEY",
        "model":   "CLAUDE_MODEL",
    },
    "ChatGPT (OpenAI)": {
        "api_key": "OPENAI_API_KEY",
        "model":   "OPENAI_MODEL",
    },
    "Ollama (Local)": {
        "host":  "OLLAMA_HOST",
        "model": "OLLAMA_MODEL",
    },
    "LM Studio (Local)": {
        "host":  "LMSTUDIO_HOST",
        "model": "LMSTUDIO_MODEL",
    },
}

_FIELD_META = {
    "api_key": ("API Key",   True),   # (label, is_secret)
    "model":   ("Model",     False),
    "host":    ("Host URL",  False),
}


class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, cfg: dict, on_save):
        super().__init__(parent)
        self.title("EMA — Settings")
        self.geometry("520x580")
        self.resizable(False, False)
        self.grab_set()

        self.cfg = cfg
        self.on_save = on_save
        self._entries: dict[str, ctk.StringVar] = {}

        self._build_ui()
        self.after(100, self.lift)

    # ──────────────────────────────────────────────────────────────── UI ──

    def _build_ui(self):
        pad = {"padx": 18, "pady": 6}

        ctk.CTkLabel(self, text="⚙️  EMA Settings",
                     font=("Segoe UI", 16, "bold")).pack(pady=(18, 4))

        # Active backend selector
        ctk.CTkLabel(self, text="Active Backend",
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", **pad)

        from backends import BACKENDS
        self.backend_var = ctk.StringVar(value=self.cfg["backend"])
        ctk.CTkOptionMenu(
            self, values=list(BACKENDS.keys()),
            variable=self.backend_var,
            command=self._on_backend_change,
            width=320,
        ).pack(anchor="w", **pad)

        # Idle timeout
        ctk.CTkLabel(self, text="Idle Nudge Timeout (seconds)",
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", **pad)
        self.timeout_var = ctk.StringVar(value=str(self.cfg.get("idle_timeout", 45)))
        ctk.CTkEntry(self, textvariable=self.timeout_var, width=120).pack(anchor="w", **pad)

        # Divider
        ctk.CTkFrame(self, height=2, fg_color="#444").pack(fill="x", padx=18, pady=10)

        ctk.CTkLabel(self, text="Backend Configuration  (secrets saved to .env)",
                     font=("Segoe UI", 11, "bold"), text_color="#aaa").pack(anchor="w", **pad)

        self.detail_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.detail_frame.pack(fill="both", expand=True, **pad)

        self._render_backend_fields(self.backend_var.get())

        # Save / Cancel
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(pady=14)
        ctk.CTkButton(btn_row, text="Save", width=110, command=self._save).pack(side="left", padx=8)
        ctk.CTkButton(btn_row, text="Cancel", width=110,
                      fg_color="#555", command=self.destroy).pack(side="left", padx=8)

    def _on_backend_change(self, value: str):
        for w in self.detail_frame.winfo_children():
            w.destroy()
        self._entries.clear()
        self._render_backend_fields(value)

    def _render_backend_fields(self, backend_name: str):
        b_cfg = self.cfg["backends"].get(backend_name, {})
        for field_key, current_val in b_cfg.items():
            label_text, is_secret = _FIELD_META.get(field_key, (field_key, False))
            ctk.CTkLabel(self.detail_frame, text=label_text,
                         font=("Segoe UI", 11)).pack(anchor="w", pady=(6, 0))
            var = ctk.StringVar(value=current_val)
            ctk.CTkEntry(
                self.detail_frame, textvariable=var,
                width=400, show="•" if is_secret else "",
            ).pack(anchor="w")
            self._entries[field_key] = var

    # ────────────────────────────────────────────────────────────── Save ──

    def _save(self):
        # Validate timeout
        try:
            timeout = int(self.timeout_var.get())
            assert timeout >= 5
        except (ValueError, AssertionError):
            messagebox.showerror("Invalid", "Idle timeout must be an integer ≥ 5 seconds.")
            return

        backend_name = self.backend_var.get()

        # 1. Update in-memory cfg (non-secret fields)
        self.cfg["backend"] = backend_name
        self.cfg["idle_timeout"] = timeout
        for field_key, var in self._entries.items():
            self.cfg["backends"][backend_name][field_key] = var.get()

        # 2. Persist UI state (no secrets) → config.json
        cfg_module.save(self.cfg)

        # 3. Persist secrets + env-mapped fields → .env
        env_updates = {"IDLE_TIMEOUT": str(timeout)}
        field_env_map = _ENV_MAP.get(backend_name, {})
        for field_key, var in self._entries.items():
            env_key = field_env_map.get(field_key)
            if env_key:
                env_updates[env_key] = var.get()
                # Also update os.environ so the running app picks it up immediately
                os.environ[env_key] = var.get()

        cfg_module.save_env(env_updates)

        self.on_save(self.cfg)
        self.destroy()

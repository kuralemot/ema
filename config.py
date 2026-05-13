"""
Config management for EMA.

Non-sensitive UI state  → config.json   (committed, safe)
API keys & secrets      → .env          (git-ignored, never committed)
"""

import json
import os
from pathlib import Path

# Load .env before anything else
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass  # python-dotenv not installed; rely on OS environment variables

CONFIG_PATH = Path(__file__).parent / "config.json"

# ── Defaults for non-secret UI settings ──────────────────────────────────────
UI_DEFAULTS = {
    "backend": "Ollama (Local)",
    "theme": "dark",
}


# ── Read secrets / hosts / models from environment ───────────────────────────
def _env(key: str, fallback: str = "") -> str:
    return os.environ.get(key, fallback)


def load() -> dict:
    """Return merged config dict (UI state + secrets from env)."""
    # 1. Start with UI defaults
    cfg = dict(UI_DEFAULTS)

    # 2. Override with saved JSON (non-secret fields only)
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg.update({k: v for k, v in saved.items() if k in UI_DEFAULTS})
        except Exception:
            pass

    # 3. Inject secrets + connection details from environment
    cfg["idle_timeout"] = int(_env("IDLE_TIMEOUT", "45"))

    cfg["backends"] = {
        "Claude (Anthropic)": {
            "api_key": _env("ANTHROPIC_API_KEY"),
            "model":   _env("CLAUDE_MODEL", "claude-sonnet-4-5"),
        },
        "ChatGPT (OpenAI)": {
            "api_key": _env("OPENAI_API_KEY"),
            "model":   _env("OPENAI_MODEL", "gpt-4o-mini"),
        },
        "Ollama (Local)": {
            "host":  _env("OLLAMA_HOST", "http://localhost:11434"),
            "model": _env("OLLAMA_MODEL", "llama3"),
        },
        "LM Studio (Local)": {
            "host":  _env("LMSTUDIO_HOST", "http://localhost:1234/v1"),
            "model": _env("LMSTUDIO_MODEL", "local-model"),
        },
    }

    return cfg


def save(cfg: dict) -> None:
    """Persist only non-secret UI state to config.json."""
    safe = {k: cfg[k] for k in UI_DEFAULTS if k in cfg}
    safe["backend"] = cfg.get("backend", UI_DEFAULTS["backend"])
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(safe, f, indent=2, ensure_ascii=False)


def save_env(updates: dict) -> None:
    """
    Write updated secret values back to .env.
    Only touches keys that are already present in the file.
    """
    env_path = Path(__file__).parent / ".env"
    if not env_path.exists():
        return

    lines = env_path.read_text(encoding="utf-8").splitlines(keepends=True)
    result = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            result.append(line)
            continue
        key, _, _ = stripped.partition("=")
        key = key.strip()
        if key in updates:
            result.append(f"{key}={updates[key]}\n")
        else:
            result.append(line)
    env_path.write_text("".join(result), encoding="utf-8")


def build_backend(cfg: dict):
    """Instantiate the currently selected backend from config."""
    from backends import BACKENDS
    name = cfg["backend"]
    cls = BACKENDS.get(name)
    if cls is None:
        raise ValueError(f"Unknown backend: {name}")
    kwargs = cfg["backends"].get(name, {})
    return cls(**kwargs)

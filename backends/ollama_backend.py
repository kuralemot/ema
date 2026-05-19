from typing import Iterator
import json
import requests
from .base import BaseBackend


class OllamaBackend(BaseBackend):
    name = "Ollama (Local)"

    DEFAULT_MODEL = "llama3"
    DEFAULT_HOST = "http://localhost:11434"

    def __init__(self, model: str = DEFAULT_MODEL, host: str = DEFAULT_HOST, **_):
        self.model = model
        self.host = host.rstrip("/")

    def chat(self, messages: list[dict]) -> str:
        url = f"{self.host}/api/chat"
        payload = {"model": self.model, "messages": messages, "stream": False}
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def stream_chat(self, messages: list[dict]) -> Iterator[str]:
        url = f"{self.host}/api/chat"
        payload = {"model": self.model, "messages": messages, "stream": True}
        with requests.post(url, json=payload, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line:
                    data = json.loads(line)
                    token = data.get("message", {}).get("content", "")
                    if token:
                        yield token
                    if data.get("done"):
                        break

    def stop_model(self):
        """Unload the model from Ollama's memory (keep_alive=0)."""
        try:
            requests.post(
                f"{self.host}/api/generate",
                json={"model": self.model, "keep_alive": 0},
                timeout=5,
            )
        except Exception:
            pass

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self.host}/api/tags", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False

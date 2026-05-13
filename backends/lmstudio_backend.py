from typing import Iterator
from .base import BaseBackend


class LMStudioBackend(BaseBackend):
    """LM Studio exposes an OpenAI-compatible API on localhost:1234."""

    name = "LM Studio (Local)"

    DEFAULT_MODEL = "local-model"
    DEFAULT_HOST = "http://localhost:1234/v1"

    def __init__(self, model: str = DEFAULT_MODEL, host: str = DEFAULT_HOST, **_):
        self.model = model
        self.host = host
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(base_url=self.host, api_key="lm-studio")
        return self._client

    def chat(self, messages: list[dict]) -> str:
        client = self._get_client()
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=1024,
        )
        return response.choices[0].message.content

    def stream_chat(self, messages: list[dict]) -> Iterator[str]:
        client = self._get_client()
        stream = client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=1024,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    def is_available(self) -> bool:
        try:
            import requests
            resp = requests.get(f"{self.host}/models", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False

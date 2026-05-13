from typing import Iterator
from .base import BaseBackend


class ClaudeBackend(BaseBackend):
    name = "Claude (Anthropic)"

    DEFAULT_MODEL = "claude-sonnet-4-5"

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL):
        self.api_key = api_key
        self.model = model
        self._client = None

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def _split_system(self, messages: list[dict]):
        """Separate system prompt from conversation messages."""
        system = ""
        conv = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            else:
                conv.append(m)
        return system, conv

    def chat(self, messages: list[dict]) -> str:
        client = self._get_client()
        system, conv = self._split_system(messages)
        kwargs = dict(model=self.model, max_tokens=1024, messages=conv)
        if system:
            kwargs["system"] = system
        response = client.messages.create(**kwargs)
        return response.content[0].text

    def stream_chat(self, messages: list[dict]) -> Iterator[str]:
        client = self._get_client()
        system, conv = self._split_system(messages)
        kwargs = dict(model=self.model, max_tokens=1024, messages=conv)
        if system:
            kwargs["system"] = system
        with client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield text

    def is_available(self) -> bool:
        try:
            import anthropic  # noqa: F401
            return bool(self.api_key)
        except ImportError:
            return False

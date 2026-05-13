from abc import ABC, abstractmethod
from typing import Iterator


class BaseBackend(ABC):
    """Abstract base class for all LLM backends."""

    name: str = "Base"

    @abstractmethod
    def chat(self, messages: list[dict]) -> str:
        """Send messages and return full response string."""
        ...

    @abstractmethod
    def stream_chat(self, messages: list[dict]) -> Iterator[str]:
        """Send messages and yield response tokens one by one."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this backend is reachable / configured."""
        ...

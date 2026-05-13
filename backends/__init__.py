from .base import BaseBackend
from .claude_backend import ClaudeBackend
from .openai_backend import OpenAIBackend
from .ollama_backend import OllamaBackend
from .lmstudio_backend import LMStudioBackend

BACKENDS = {
    "Claude (Anthropic)": ClaudeBackend,
    "ChatGPT (OpenAI)": OpenAIBackend,
    "Ollama (Local)": OllamaBackend,
    "LM Studio (Local)": LMStudioBackend,
}

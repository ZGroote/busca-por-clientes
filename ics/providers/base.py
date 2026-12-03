from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Result:
    text: str
    usage: dict | None
    model: str
    provider: str
    duration_s: float
    error: str | None = None


class ProviderUnavailable(RuntimeError):
    """O chamador pode manter a tarefa na fila."""

    def __init__(self, message: str, *, result: Result | None = None):
        super().__init__(message)
        self.result = result


class ProviderConfigurationError(ValueError):
    """A tarefa precisa de configuração corrigida antes de nova tentativa."""

    def __init__(self, message: str, *, result: Result | None = None):
        super().__init__(message)
        self.result = result


class PromptTooLargeError(ValueError):
    """O prompt excede a capacidade da linha de comando."""


class Provider(Protocol):
    def run(
        self, prompt: str, *, model: str, max_seconds: float, max_output_tokens: int
    ) -> Result: ...

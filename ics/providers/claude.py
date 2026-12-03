from .base import ProviderUnavailable, Result

ENABLED = False
REASON = "Claude por assinatura: autorização para automação não estabelecida (ADR-007)."


def run(prompt: str, *, model: str, max_seconds: float, max_output_tokens: int) -> Result:
    raise ProviderUnavailable(REASON)

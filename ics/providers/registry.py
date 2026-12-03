import shutil
import tomllib
from pathlib import Path

from . import antigravity, claude, codex
from .base import Provider, ProviderUnavailable, Result

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "providers.toml"
_PROVIDERS = {"antigravity": antigravity, "claude": claude, "codex": codex}


class Registry:
    """Resolve o modelo por papel. A fila limita tentativas e ics.usage registra o consumo."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG):
        with config_path.open("rb") as config:
            self._config = tomllib.load(config)

    def get_provider(self, name: str) -> Provider:
        adapter = _PROVIDERS.get(name)
        if adapter is None:
            raise ProviderUnavailable(f"Provedor sem adaptador: {name}.")
        if not adapter.ENABLED:
            raise ProviderUnavailable(adapter.REASON)
        if self._config["providers"].get(name, {}).get("enabled") is not True:
            raise ProviderUnavailable(f"Provedor desabilitado na configuração: {name}.")
        if name == "antigravity" and shutil.which("agy") is None:
            raise ProviderUnavailable("Antigravity indisponível: agy ausente no PATH.")
        return adapter

    def run(self, prompt: str, *, role: str) -> Result:
        settings = self._config["roles"][role]
        provider = self.get_provider(settings["provider"])
        return provider.run(
            prompt,
            model=settings["model"],
            max_seconds=settings["max_seconds"],
            max_output_tokens=settings["max_output_tokens"],
        )

import json
import os
import sys

import pytest

from ics.providers import (
    PromptTooLargeError,
    ProviderConfigurationError,
    ProviderUnavailable,
    antigravity,
    claude,
    codex,
)
from ics.providers.registry import Registry


@pytest.fixture
def fake_agy(tmp_path, monkeypatch):
    script = tmp_path / "fake_agy.py"
    real_run = antigravity.subprocess.run

    def execute(command, **kwargs):
        assert command[0] == "agy-falso"
        return real_run([sys.executable, "-B", str(script), *command[1:]], **kwargs)

    monkeypatch.setattr(antigravity.shutil, "which", lambda name: "agy-falso")
    monkeypatch.setattr(antigravity.subprocess, "run", execute)
    return script


@pytest.fixture
def agy_enabled(tmp_path):
    """Registry com antigravity habilitado: a config real o mantém desabilitado (ADR-007 emenda 1)."""
    from ics.providers.registry import DEFAULT_CONFIG

    config = tmp_path / "providers-enabled.toml"
    text = DEFAULT_CONFIG.read_text(encoding="utf-8")
    marker = "[providers.antigravity]\n"
    head, rest = text.split(marker, 1)
    rest = rest.replace("enabled = false", "enabled = true", 1)
    config.write_text(head + marker + rest, encoding="utf-8")
    return Registry(config)


def test_registry_passes_explicit_model_and_collects_usage(fake_agy, agy_enabled):
    fake_agy.write_text(
        "import sys, tempfile\n"
        "from pathlib import Path\n"
        "cwd = Path.cwd()\n"
        "assert cwd.parent == Path(tempfile.gettempdir()).resolve()\n"
        "assert cwd.name.startswith('ics-agy-')\n"
        "assert not list(cwd.iterdir())\n"
        "assert sys.argv[1] == '-p=--help'\n"
        "assert sys.argv[2:6] == "
        "['--model', 'gemini-4-hydrogen-low', '--output-format', 'json']\n"
        "assert '--print-timeout=60000ms' in sys.argv\n"
        "assert '--sandbox' in sys.argv\n"
        "print('{\"status\":\"SUCCESS\",\"response\":\"OK\",\"usage\":{\"output_tokens\":2}}')\n",
        encoding="utf-8",
    )
    result = agy_enabled.run("--help", role="triagem")
    assert result.text == "OK"
    assert result.usage == {"output_tokens": 2}
    assert result.model == "gemini-4-hydrogen-low"
    assert result.provider == "antigravity"
    assert result.duration_s > 0
    assert result.error is None


@pytest.mark.parametrize(
    ("payload", "usage", "error"),
    [
        ("invalid json", None, "JSON"),
        ({"status": "SUCCESS", "response": "OK"}, None, None),
        ({"status": "SUCCESS", "response": "OK", "usage": {"output_tokens": 3}},
         {"output_tokens": 3}, "excedido"),
    ],
)
def test_agy_response(fake_agy, payload, usage, error):
    output = json.dumps(payload) if isinstance(payload, dict) else payload
    fake_agy.write_text(f"print({output!r})\n", encoding="utf-8")
    result = antigravity.run("Teste", model="fake", max_seconds=5, max_output_tokens=2)
    assert result.usage == usage
    if error:
        assert error in result.error
        assert result.text == ""
    else:
        assert result.error is None
        assert result.text == "OK"


def test_agy_failure_preserves_usage(fake_agy):
    fake_agy.write_text(
        "print('{\"status\":\"ERROR\",\"error\":\"quota exhausted\",\"usage\":{\"output_tokens\":1}}')\n"
        "raise SystemExit(1)\n",
        encoding="utf-8",
    )
    with pytest.raises(ProviderUnavailable, match="quota exhausted") as failure:
        antigravity.run("Teste", model="fake", max_seconds=5, max_output_tokens=2)
    assert failure.value.result.usage == {"output_tokens": 1}


def test_invalid_model_is_configuration_error(fake_agy):
    fake_agy.write_text(
        "print('{\"status\":\"ERROR\",\"error\":\"invalid model selection: unknown\"}')\n"
        "raise SystemExit(1)\n",
        encoding="utf-8",
    )
    with pytest.raises(ProviderConfigurationError, match="invalid model selection"):
        antigravity.run("Teste", model="unknown", max_seconds=5, max_output_tokens=2)


@pytest.mark.skipif(os.name != "nt", reason="Limite de CreateProcessW")
def test_oversized_windows_prompt_is_rejected_before_launch(fake_agy):
    with pytest.raises(PromptTooLargeError, match="Windows"):
        antigravity.run("😀" * 17000, model="fake", max_seconds=5, max_output_tokens=2)


def test_agy_timeout(fake_agy):
    fake_agy.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    result = antigravity.run("Teste", model="fake", max_seconds=0.2, max_output_tokens=2)
    assert result.error == "Timeout do agy."
    assert result.duration_s < 5


def test_missing_agy(monkeypatch, agy_enabled):
    monkeypatch.setattr(antigravity.shutil, "which", lambda name: None)
    with pytest.raises(ProviderUnavailable, match="PATH"):
        agy_enabled.run("Teste", role="triagem")
    with pytest.raises(ProviderUnavailable, match="PATH"):
        antigravity.run("Teste", model="fake", max_seconds=5, max_output_tokens=2)


@pytest.mark.parametrize("adapter", [claude, codex])
def test_subscription_adapters_disabled(adapter, tmp_path):
    name = adapter.__name__.split(".")[-1]
    config = tmp_path / "providers.toml"
    config.write_text(f"[providers.{name}]\nenabled = true\n", encoding="utf-8")
    assert adapter.ENABLED is False
    with pytest.raises(ProviderUnavailable, match="ADR-007"):
        adapter.run("Teste", model="fake", max_seconds=5, max_output_tokens=2)
    with pytest.raises(ProviderUnavailable, match="ADR-007"):
        Registry(config).get_provider(name)


def test_registry_respects_disabled_config(tmp_path):
    config = tmp_path / "providers.toml"
    config.write_text("[providers.antigravity]\nenabled = false\n", encoding="utf-8")
    with pytest.raises(ProviderUnavailable, match="desabilitado"):
        Registry(config).get_provider("antigravity")


@pytest.mark.skipif(os.getenv("ICS_TEST_AGY") != "1", reason="Teste manual com agy real")
def test_agy_manual():
    result = Registry().run("Responda apenas OK. Não utilize ferramentas.", role="triagem")
    assert result.error is None
    assert result.text.strip() == "OK"


def test_real_config_keeps_antigravity_disabled():
    with pytest.raises(ProviderUnavailable, match="desabilitado"):
        Registry().run("Teste", role="triagem")

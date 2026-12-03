import json
import math
import os
import shutil
import subprocess
import tempfile
from time import monotonic

from .base import PromptTooLargeError, ProviderConfigurationError, ProviderUnavailable, Result

ENABLED = True


def run(prompt: str, *, model: str, max_seconds: float, max_output_tokens: int) -> Result:
    if not model.strip():
        raise ProviderConfigurationError("Informe o modelo explicitamente.")
    if type(max_seconds) not in (int, float) or not math.isfinite(max_seconds) or max_seconds <= 0:
        raise ProviderConfigurationError("max_seconds deve ser positivo e finito.")
    if type(max_output_tokens) is not int or max_output_tokens <= 0:
        raise ProviderConfigurationError("max_output_tokens deve ser um inteiro positivo.")

    executable = shutil.which("agy")
    if executable is None:
        raise ProviderUnavailable("Antigravity indisponível: agy ausente no PATH.")
    command = [
        executable, f"-p={prompt}", "--model", model, "--output-format", "json",
        "--sandbox",
        f"--print-timeout={max(1, int(max_seconds * 1000))}ms",
    ]
    if os.name == "nt":
        # CreateProcessW conta unidades UTF-16, incluindo aspas e o NUL final.
        command_units = len(subprocess.list2cmdline(command).encode("utf-16-le")) // 2
        if command_units >= 32767:
            raise PromptTooLargeError("Prompt excede o limite da linha de comando do Windows.")
    start = monotonic()

    # Arquivo evita esperar por EOF de um pipe herdado após o timeout no Windows.
    with tempfile.TemporaryDirectory(prefix="ics-agy-") as workdir, tempfile.TemporaryFile() as stdout:
        try:
            completed = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=stdout,
                stderr=subprocess.DEVNULL, timeout=max_seconds, cwd=workdir,
            )
        except subprocess.TimeoutExpired:
            return Result("", None, model, "antigravity", monotonic() - start, "Timeout do agy.")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 206:
                raise PromptTooLargeError("Prompt excede o limite da linha de comando do Windows.") from exc
            raise ProviderUnavailable(f"Falha ao iniciar agy: {exc.strerror}") from exc
        duration = monotonic() - start
        stdout.seek(0)
        try:
            payload = json.load(stdout)
        except (ValueError, UnicodeError):
            payload = None

    if not isinstance(payload, dict):
        if completed.returncode:
            raise ProviderUnavailable(f"agy falhou (código {completed.returncode}).")
        return Result("", None, model, "antigravity", duration, "Envelope JSON inválido.")

    usage = payload.get("usage")
    if not isinstance(usage, dict):
        usage = None
    if completed.returncode or payload.get("status") != "SUCCESS":
        error = payload.get("error") or f"agy falhou (código {completed.returncode})."
        result = Result("", usage, model, "antigravity", duration, str(error))
        if result.error.casefold().startswith("invalid model selection"):
            raise ProviderConfigurationError(result.error, result=result)
        raise ProviderUnavailable(result.error, result=result)

    response = payload.get("response")
    if not isinstance(response, str):
        return Result("", usage, model, "antigravity", duration, "Resposta ausente ou inválida.")
    # shortcut: agy não expõe teto de geração, validar o uso reportado até haver suporte na CLI.
    output_tokens = usage.get("output_tokens") if usage is not None else None
    if type(output_tokens) is int and output_tokens > max_output_tokens:
        return Result("", usage, model, "antigravity", duration, "Limite de tokens de saída excedido.")
    return Result(response, usage, model, "antigravity", duration)

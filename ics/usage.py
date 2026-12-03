"""Coleta o consumo de tokens por tarefa nos logs locais das CLIs.

Cada chamada da CLI anexa um evento. Janelas sobrepostas podem contabilizar
o mesmo consumo mais de uma vez na agregação. Sem filtro de sessão, a janela
mistura todos os agentes do provedor presentes nos logs consultados.

Os tokens de raciocínio do Antigravity não são coletados. O CLI informa
`thinking_tokens` na saída JSON, mas o campo não foi localizado nos logs.
"""

import argparse
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


OUTPUT = Path(r"C:\ics\telemetry\usage.jsonl")
FIELDS = ("entrada", "saida", "cache_escrito", "cache_lido")
INPUT_INCLUDES_CACHE = {"claude": False, "codex": True, "antigravity": None}
SOURCE_FIELDS = {
    "claude": ("input_tokens", "output_tokens", "cache_creation_input_tokens",
               "cache_read_input_tokens"),
    "codex": ("input_tokens", "output_tokens", "cache_write_input_tokens",
              "cached_input_tokens"),
    "antigravity": ("input_tokens", "output_tokens", "cache_write_tokens",
                    "cache_read_tokens"),
}


def log_root(provider):
    if provider == "claude":
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        project = re.sub(r"[^a-zA-Z0-9_-]", "-", str(Path.cwd().resolve()))
        return config / "projects" / project
    if provider == "codex":
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    return Path.home() / ".gemini/antigravity-cli/brain"


def timestamp(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("informe o fuso horario no timestamp ISO")
    return result.astimezone(UTC)


def object_or_empty(value):
    return value if isinstance(value, dict) else {}


def records(*paths):
    pending = b""
    for path in paths:
        with path.open("rb") as stream:
            for fragment in stream:
                line = pending + fragment
                if not line.endswith(b"\n"):
                    pending = line
                    continue
                pending = b""
                if line.strip():
                    try:
                        yield object_or_empty(json.loads(line))
                    except ValueError:
                        raise ValueError(f"JSONL invalido em {path.name}") from None
    if pending.strip():
        try:
            yield object_or_empty(json.loads(pending))
        except ValueError:
            # A CLI can still be appending the final line.
            return


def counters(provider, data):
    values = (data.get(key) for key in SOURCE_FIELDS[provider])
    return tuple(value if type(value) is int and value >= 0 else None for value in values)


def claude_usage(root, start, end, session_id):
    messages = {}
    for path in sorted(root.rglob("*.jsonl")):
        for row in records(path):
            if session_id and session_id != row.get("sessionId"):
                if path.relative_to(root).parts[0] not in {session_id, f"{session_id}.jsonl"}:
                    continue
            message = object_or_empty(row.get("message"))
            if not message.get("id") or not row.get("timestamp"):
                continue
            if "usage" not in message and not message.get("model"):
                continue
            at = timestamp(row["timestamp"])
            if not start <= at < end:
                continue
            key = message["id"]
            if key not in messages or at >= messages[key][0]:
                messages[key] = (at, message.get("model"),
                                 counters("claude", object_or_empty(message.get("usage"))))
    for _, model, values in messages.values():
        yield model, values


def codex_usage(root, start, end, session_id):
    for path in sorted(root.glob("*/*/*/rollout-*.jsonl")):
        if session_id and not path.stem.endswith(f"-{session_id}"):
            continue
        previous = None
        model = None
        for row in records(path):
            payload = object_or_empty(row.get("payload"))
            if row.get("type") in {"turn_context", "session_meta"}:
                model = payload.get("model") or model
            if row.get("type") != "event_msg" or payload.get("type") != "token_count":
                continue
            info = object_or_empty(payload.get("info"))
            if not info or not row.get("timestamp"):
                continue
            at = timestamp(row["timestamp"])
            if at >= end:
                break
            total = counters("codex", object_or_empty(info.get("total_token_usage")))
            if previous is None:
                # A fork can start with a total inherited from its parent.
                last = object_or_empty(info.get("last_token_usage"))
                values = counters("codex", last) if last else total
            else:
                values = tuple(
                    current - prior if current is not None and prior is not None
                    and current >= prior else None
                    for current, prior in zip(total, previous)
                )
            duplicate = previous == total and any(value is not None for value in total)
            previous = total
            if at >= start and not duplicate:
                yield payload.get("model") or model, values


def antigravity_usage(root, start, end, session_id):
    for logs in sorted(root.glob("*/.system_generated/logs")):
        if session_id and logs.parent.parent.name != session_id:
            continue
        # Rotation can split a JSON record between consecutive chunks.
        sources = (
            sorted(logs.glob("chunks/transcript/*.jsonl")),
            sorted(logs.glob("chunks/transcript_full/*.jsonl")),
            list(logs.glob("transcript_full.jsonl")),
        )
        steps = {}
        for paths in sources:
            for row in records(*paths):
                if row.get("type") != "PLANNER_RESPONSE" or not row.get("created_at"):
                    continue
                at = timestamp(row["created_at"])
                if not start <= at < end:
                    continue
                index = row.get("step_index")
                if type(index) is not int:
                    yield row.get("model"), (None,) * len(FIELDS)
                    continue
                if index not in steps or at >= steps[index][0]:
                    steps[index] = at, row.get("model"), counters("antigravity", row)
        for _, model, values in steps.values():
            yield model, values


def collect(provider, since, until, root, *, session_id=None, agent=None, task_id=None):
    """Summarize a half-open window for one provider, optionally within one session."""
    start, end = timestamp(since), timestamp(until)
    if start >= end:
        raise ValueError("--until deve ser posterior a --since")
    readers = {"claude": claude_usage, "codex": codex_usage, "antigravity": antigravity_usage}
    models = {}
    for model, values in readers[provider](root, start, end, session_id):
        name = model if isinstance(model, str) and model else "indisponivel"
        totals = models.setdefault(name, dict.fromkeys(FIELDS, 0))
        for field, value in zip(FIELDS, values):
            prior = totals[field]
            totals[field] = None if prior is None or value is None else prior + value
    return {
        "execucao_id": str(uuid4()),
        "tarefa_id": task_id,
        "agente_id": agent or provider,
        "provedor": provider,
        "sessao_id": session_id,
        "escopo": "sessao" if session_id else "janela_sem_isolamento",
        "inicio": start.isoformat(),
        "fim": end.isoformat(),
        "criado_em": datetime.now(UTC).isoformat(),
        "origem": "log_local",
        "entrada_inclui_cache": INPUT_INCLUDES_CACHE[provider],
        "indisponivel": not models or "indisponivel" in models or any(
            value is None for totals in models.values() for value in totals.values()
        ),
        "modelos": models,
    }


def append_event(path, event):
    """Anexa um evento ao JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as stream:
        stream.write((json.dumps(event) + "\n").encode("utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, help="provedor ou nome do agente")
    parser.add_argument("--provider", choices=SOURCE_FIELDS, help="provedor para um agente nomeado")
    parser.add_argument("--since", required=True)
    parser.add_argument("--until", required=True, help="fim exclusivo da janela")
    parser.add_argument("--session-id")
    parser.add_argument("--task-id")
    args = parser.parse_args(argv)
    provider = args.provider or args.agent.lower()
    if provider not in SOURCE_FIELDS:
        parser.error("use claude, codex ou antigravity em --agent ou informe --provider")
    try:
        event = collect(provider, args.since, args.until, log_root(provider),
                        session_id=args.session_id, agent=args.agent, task_id=args.task_id)
        append_event(OUTPUT, event)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(event))


if __name__ == "__main__":
    main()

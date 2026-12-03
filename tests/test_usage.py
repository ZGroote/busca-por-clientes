import json

from ics import usage


START = "2026-12-03T12:00:00Z"
END = "2026-12-03T13:00:00Z"
BEFORE = "2026-12-03T11:00:00Z"


def write_log(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_claude_counts_final_message_usage_once(tmp_path):
    def row(message_id, output, timestamp=START):
        return {"timestamp": timestamp, "sessionId": "s", "message": {
            "id": message_id, "model": "sonnet", "usage": {
                "input_tokens": 2, "output_tokens": output,
                "cache_creation_input_tokens": 3, "cache_read_input_tokens": 4,
            },
        }}

    write_log(tmp_path / "s.jsonl", row("m", 1), row("m", 8), row("before", 9, BEFORE))
    write_log(tmp_path / "s/subagents/a.jsonl", row("m", 8), row("end", 9, END))
    event = usage.collect("claude", START, END, tmp_path)
    assert event["modelos"]["sonnet"] == {
        "entrada": 2, "saida": 8, "cache_escrito": 3, "cache_lido": 4,
    }
    assert event["indisponivel"] is False
    assert event["entrada_inclui_cache"] is False


def test_codex_uses_baseline_and_attributes_delta_to_current_model(tmp_path):
    def context(model):
        return {"type": "turn_context", "payload": {"model": model}}

    def count(timestamp, input_tokens, output_tokens, cache):
        return {"type": "event_msg", "timestamp": timestamp, "payload": {
            "type": "token_count", "info": {"total_token_usage": {
                "input_tokens": input_tokens, "output_tokens": output_tokens,
                "cached_input_tokens": cache,
            }},
        }}

    write_log(
        tmp_path / "2026/12/03/rollout-s.jsonl",
        context("old"), count(BEFORE, 30, 5, 20), context("new"),
        count(START, 41, 9, 27), count(START, 41, 9, 27),
        count(END, 70, 12, 35),
    )
    event = usage.collect("codex", START, END, tmp_path)
    assert event["modelos"] == {
        "new": {"entrada": 11, "saida": 4, "cache_escrito": None, "cache_lido": 7},
    }
    assert event["indisponivel"] is True
    assert event["entrada_inclui_cache"] is True


def test_antigravity_merges_transcript_copies_by_step(tmp_path):
    def step(index):
        return {"step_index": index, "created_at": START, "type": "PLANNER_RESPONSE",
                "model": "gemini", "input_tokens": 5, "output_tokens": 2,
                "cache_read_tokens": 1}

    logs = tmp_path / "s/.system_generated/logs"
    chunks = logs / "chunks/transcript"
    chunks.mkdir(parents=True)
    chunk = json.dumps(step(1)) + "\n" + json.dumps(step(2)) + "\n"
    split = chunk.index("input_tokens") + 3
    (chunks / "0.jsonl").write_bytes(chunk[:split].encode())
    (chunks / "1.jsonl").write_bytes(chunk[split:].encode())
    write_log(logs / "transcript_full.jsonl", step(1), step(2), step(3))
    write_log(logs / "chunks/transcript_full/0.jsonl", step(3), step(4))
    event = usage.collect("antigravity", START, END, tmp_path, session_id="s")
    assert event["modelos"]["gemini"] == {
        "entrada": 20, "saida": 8, "cache_escrito": None, "cache_lido": 4,
    }
    assert event["entrada_inclui_cache"] is None


def test_cli_appends_one_event_per_call_and_prints_json(tmp_path, monkeypatch, capsys):
    output = tmp_path / "telemetry/usage.jsonl"
    monkeypatch.setattr(usage, "OUTPUT", output)
    monkeypatch.setattr(usage, "log_root", lambda provider: tmp_path / "logs")
    args = ["--agent", "codex", "--since", START, "--until", END]
    usage.main(args)
    usage.main(args)
    printed = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [json.loads(line) for line in output.read_text().splitlines()] == printed
    assert len(printed) == 2
    assert printed[0]["origem"] == "log_local"
    assert printed[0]["indisponivel"] is True
    assert printed[0]["modelos"] == {}

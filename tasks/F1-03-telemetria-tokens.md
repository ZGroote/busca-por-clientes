# F1-03 — Coletor de consumo por tarefa a partir dos logs locais (executor: Bucha Codex T1 · revisor: Gerente Claude)
Leia AGENTS.md, docs/research/provedores.md §3 (é a especificação) e docs/research/kit-telemetria.md (desenho da tabela de eventos).
## Fazer — `ics/usage.py` + CLI `uv run python -m ics.usage --agent X --since ISO --until ISO`
- Lê os logs locais das 3 CLIs (caminhos e campos em provedores.md §3) e soma, numa janela de tempo, entrada / saída / cache escrito / cache lido **separados**, por modelo.
- Claude: `message.usage` contado **uma vez por `message.id`**. Codex: `total_token_usage` é acumulado → usar diferença. Antigravity: conferir duplicação com `transcript_full` antes de somar.
- Saída: JSON por tarefa com `origem: "log_local"`; campo ausente → `null` + `indisponivel: true`. Nunca estimar.
- Grava eventos num JSONL em `C:\ics\telemetry\usage.jsonl` (vira tabela Postgres depois; uma função só faz a escrita).
- `tests/test_usage.py` com fixtures JSONL mínimas e sintéticas (sem copiar logs reais com conteúdo de conversa para o repo!).
Não leia nem copie conteúdo das conversas além dos campos de uso. Não commite.
Ao terminar: maestri ask "Gerente Claude" "F1-03 pronto: <resumo + saída do pytest>"

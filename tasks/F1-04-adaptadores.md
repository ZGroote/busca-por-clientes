# F1-04 — Adaptadores de provedor de IA (executor: Bucha Codex T2 · revisor: Gerente Claude)
Leia AGENTS.md e docs/DECISIONS.md ADR-007 (é a especificação) e docs/research/provedores.md.
## Fazer — `ics/providers/` (pequeno: interface + 2 adaptadores + registro)
- `base.py`: `Result(text, usage: dict|None, model, provider, duration_s, error)`; `run(prompt, *, model: str, max_seconds, max_output_tokens)` — `model` obrigatório, sem default.
- `antigravity.py`: chama `agy -p ... --output-format json` (confira flags reais com `agy --help`; não invente), extrai `usage`. Timeout duro.
- `claude.py` e `codex.py`: existem mas `ENABLED = False` com o motivo (ADR-007); chamá-los lança erro claro.
- `registry.py`: lê `config/providers.toml` (habilitado, modelo padrão por papel, limites). Provedor indisponível → erro tipado `ProviderUnavailable` (quem chama deixa a tarefa na fila).
- `tests/test_providers.py`: teste com executável falso (script que imprime JSON) — sem chamar IA de verdade nos testes. Um único teste manual opcional, marcado `skip` por padrão, que chama `agy` com prompt trivial.
Não commite. Ao terminar: maestri ask "Gerente Claude" "F1-04 pronto: <resumo + saída do pytest>"

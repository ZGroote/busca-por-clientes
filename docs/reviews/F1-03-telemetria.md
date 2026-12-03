# F1-03 — Revisão do coletor de consumo
Gerente Claude, 2026-12-03.

## Rodada 1 — **devolvido** (um ajuste necessário)
**Conferido (testado):** `tests/test_usage.py` → 4 passed. `collect()` na janela de 2026-12-03, contra soma independente:
- Claude: igual nos 3 modelos e nos 4 campos.
- Codex: entrada 9.733.274, saída 59.847, cache lido 9.456.256, iguais.
- Antigravity: a chamada real `gemini-4-hydrogen-low` deu 25.355 / 2, igual ao JSON do CLI. Os demais totais não foram conferidos por soma independente.

**Corrigir**
- **B1.** No Codex, `entrada` **inclui** o cache lido; no Claude, não (no Antigravity os números indicam que não; confirmar ou declarar `não verificado`). Somar `entrada` entre provedores conta errado. Manter os números crus e gravar no evento um campo `entrada_inclui_cache` (`true`/`false`/`null`), com teste.
- **B2.** Docstring: cada chamada anexa um evento; janelas sobrepostas duplicam na agregação. Sem sessão, a janela mistura todos os agentes do provedor (já marcado em `escopo`).
- **B3.** Docstring: tokens de raciocínio do Antigravity não são coletados (o CLI informa `thinking_tokens`; não encontrei o campo nos logs).

**Sem ação:** `indisponivel` é sempre `true` no Antigravity porque não há cache escrito; está correto pela regra.

## Rodada 2 — **aceito**
B1–B3 conferidos; `tests/test_usage.py` + `tests/test_providers.py` → 16 passed, 1 skipped (testado). `entrada_inclui_cache` fica `null` no Antigravity (não verificado).
Limite de uso: o caminho de logs do Claude depende do diretório atual e do `CLAUDE_CONFIG_DIR` do processo. Os diretórios de sessões Codex das contas testadas apontam para os mesmos arquivos (testado).

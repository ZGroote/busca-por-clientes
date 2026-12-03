# F1-01 — `ics/fetch.py`: porta única para a internet (executor: Bucha Codex · revisor: Gerente Codex)
Leia AGENTS.md e docs/DECISIONS.md ADR-005 e ADR-006. Pacote Python já existe (`pyproject.toml`, `uv run ...`). Python 3.14.

## Fazer (um arquivo, stdlib `urllib` — não adicione dependência sem motivo escrito)
- `fetch(source_id, url, *, method="GET") -> Response(status, headers, body_bytes, sha256, fetched_at, from_cache: bool)`.
- Config por fonte em `config/sources.toml` (tomllib): `rpm`, `rph`, `rpd`, `min_interval_s`, `timeout_s`, `max_retries`, `user_agent`, `enabled`. Fonte desconhecida ou `enabled=false` → erro, nunca requisita.
- Rate limit por fonte (persistido em arquivo/SQLite simples em `C:\ics\state\` ou passado por parâmetro — escolha e justifique em 2 linhas; não precisa do Postgres agora).
- Retry com backoff exponencial + jitter; respeita `Retry-After`. 403/429 repetidos ou página com indício de CAPTCHA → **suspende a fonte** (grava estado `suspended` com motivo) e lança erro. Nunca troca UA/IP/conta para contornar.
- Conta requisições e bytes por fonte (tráfego) — expõe `stats()`.
- Grava o corpo como evidência via função `store_evidence(sha256, bytes)` injetada (o Storage Manager F1-02 fornece; por ora um stub que grava em diretório temporário).
- `tests/test_fetch.py` com servidor HTTP local (`http.server` em thread): 200, 429 com Retry-After, 403 repetido → suspensão, timeout, fonte desabilitada, limite de taxa respeitado. Sem rede externa nos testes.

## Ao terminar
`uv run pytest -q` passando; cole a saída. Não commite.
maestri ask "Gerente Codex" "F1-01 pronto: <resumo + saída do pytest>"

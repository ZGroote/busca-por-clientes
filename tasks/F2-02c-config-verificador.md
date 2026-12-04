# F2-02c — Verificador respeita todo o bloco [sources.site_estabelecimento] (executor: Pesquisador Codex; dono: Gerente Claude)

Pedido do Maestro (2026-12-04). `max_pages` já é lido (927a3f4), mas `min_interval_s`, `timeout_s`, `max_decompressed_bytes`, `max_redirects` e `user_agent` estão fixos no código (10, 20, `MAX_DECOMPRESSED`, `redirects > 3`, `ICS/0.0.1`) e coincidem com o TOML por acaso.

1. Em `ics/site_verifier.py`, um único `_configured()` lê o bloco inteiro uma vez e substitui `_configured_max_pages`. Todos os valores acima passam a vir dele (inclusive o User-Agent do robots.txt e das páginas). Argumento explícito do construtor continua valendo sobre o arquivo.
2. Sem arquivo ou sem o campo, ficam os valores atuais (os mais conservadores).
3. Teste: um TOML com valores diferentes muda o comportamento observado (cada campo).

Não mude `config/`. Sem rede, sem banco real, sem commit. Ao terminar: `maestri ask "Gerente Claude" "<resumo>"`.

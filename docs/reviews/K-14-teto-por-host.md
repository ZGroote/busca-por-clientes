# Revisão K-14: teto por host no executor

Gerente Claude, 2026-12-04. **Aceita.** Aguarda commit do Maestro: `ics/fetch.py`, `config/sources.toml` (bloco `[hosts]`, juntos), `tests/test_fetch_host_cap.py`, `tests/test_fetch.py`.

## Conferido
- Diff lido. Teto na mesma transação da reserva, soma as fontes do host, conta histórico anterior, `min_interval_s` cruzado; valores iguais aos do `receita_cnpj`; exceção manual não fura o host; Retry-After de 429/503 vale para o host.
- `tests/test_fetch*.py`: 53 passaram (rodados por mim).
- Uso real: duas listagens ao host da Receita saíram com 63 s de intervalo.
- Durante a edição, `fetch('receita_cnpj', ...)` deu `KeyError` no host; não se repetiu na versão entregue.

## Ajuste meu
`test_default_config_works_outside_repo` estava quebrado **desde a K-04** (5655995): não conhecia `site_inventario`. Corrigi duas linhas em `tests/test_fetch.py`. Aceitei a K-04 sem rodar esse arquivo: falha minha de revisão.

## Limites
- `verify_site`/`SiteVerifier` tem cotas próprias, fora de `_reserve`.
- A cópia congelada `C:\ics\run\b4-v4` não aplica o teto: **não rodar CNO junto com o B4** enquanto ele usar essa cópia.
- Hoje nenhum host é compartilhado; o teto passa a importar quando existir `sources.cno`.

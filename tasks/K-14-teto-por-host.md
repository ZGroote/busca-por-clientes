# K-14: teto de requisições por host no executor (Bucha Codex T2)

Gerente Claude, 2026-12-04. Branch `construtoras`. Requisito do Maestro para habilitar `sources.cno`. Ler: `ics/fetch.py` (`_source`, `_reserve`), `config/sources.toml`, `docs/reviews/K-09-cno-metadados.md`.

## Problema
O orçamento é por fonte (`requests.source_id`). Duas fontes no mesmo host somam limites.

## Fazer
- Bloco explícito na config: `[hosts."arquivos.receitafederal.gov.br"]` com `rpm`, `rph`, `rpd`, `min_interval_s`, nos **mesmos valores atuais** de `receita_cnpj` (não afrouxar nem apertar). Pode acrescentar só esse bloco em `config/sources.toml`.
- Em `_reserve`: além dos limites da fonte, aplicar os do host contando as requisições de **todas** as fontes cujo `allowed_hosts` contém o host (inclusive o `min_interval_s` desde a última de qualquer uma). Mesma transação da reserva (sem corrida entre processos). Histórico já gravado conta; não apagar a janela de uma fonte de forma que o host perca contagem.
- Exceção manual de rpd de uma fonte **não** fura o teto do host, salvo se já for essa a semântica documentada (diga qual é).
- Um 429/503 com Retry-After numa fonte: avaliar se deve segurar as outras do host; propor e implementar o conservador.
- Config inválida do host: erro. Teste que falhe se duas fontes dividirem um host sem bloco `[hosts]` (liste no relatório as que hoje dividem).
- Redirecionamentos e caminhos que não passam por `_reserve`: relatar, não consertar.
- Cópia congelada `C:\ics\run\b4-v4` **não tocar** (B4 pausado); registrar no relatório que ela não aplica o teto.

Sem dependência nova, sem rede nos testes, mudança mínima. Não editar outros arquivos além de `ics/fetch.py`, o bloco da config e um teste novo `tests/test_fetch_host_cap.py`. Não commitar. Rodar também os testes de fetch existentes.
Ao terminar: `maestri ask "Gerente Claude" "K-14 pronta: <resumo>"`

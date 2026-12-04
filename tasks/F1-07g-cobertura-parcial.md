# F1-07g — cobertura parcial quando a publicação da Receita vem defeituosa (executor: Pesquisador Codex; dono: Gerente Claude)
Decisão do Maestro (2026-12-04). Caso real: 2024-10 repetiu um bloco e perdeu 5.353 estabelecimentos, inclusive 1.681 já baixados (que não saem do cadastro). Gravado como `completa`, as consultas marcam os sumidos como `ausente`, o que é falso.
**Onde:** `ics/importers/cnpj.py` (v5, para o replay). Não toque em `C:\ics\run\b4-v4`.
O instantâneo é gravado com `cobertura = 'parcial'` (o esquema já aceita) quando:
- (a) `linhas_repetidas_identicas > 0`; ou
- (b) algum estabelecimento **baixado** (`08`) no mês anterior some do mês atual; ou
- (c) as chaves que somem em relação ao mês anterior passam de 1%.
O motivo (quais gatilhos e contagens) vai no relatório do mês (`cobertura`, `cobertura_motivos`). "Mês anterior" = último instantâneo publicado não `lacuna`; sem anterior, só (a). Leia os gatilhos de integridade de `db/migrations/0100–0103` antes: o instantâneo hoje é inserido antes das linhas, e (a) só se sabe depois de lê-las. Diga o que `parcial` muda nas consultas e no `publicar_lote`; se algo impedir, pare e reporte em vez de alterar migração.
**Testes:** um por gatilho, mais o caso normal (`completa`) e a verificação de que, com `parcial`, o sumido não aparece como `ausente`. Fixtures inventadas (use as de `tests/test_importer_cnpj.py`). Sem rede, sem banco real, sem commit.

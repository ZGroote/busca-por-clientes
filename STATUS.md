# STATUS (atualizado em 2026-12-04, 01:10)

**Fase atual:** **1 — Base territorial: concluída no DEV** (importação, classificação, normalização, georreferenciamento, território e persistência bitemporal). Precisa ser refeita no DEV UTF8 depois do backfill. **Fases 2 e 3** (descoberta digital e investigação determinística): código pronto, em validação no **piloto de 300**.
Coleta massiva: **proibida** até o piloto validar os protocolos (ADR-011). O piloto roda **em paralelo** com o backfill, no LAB (ciclo 0), sem esperar o histórico.

## Progresso
| Frente | Estado | Números |
|---|---|---|
| **Backfill histórico** (F1-07d) | 12 de 43 meses (**28%**), de 2023-05 a 2024-04. Pausado por instabilidade da Receita desde 00:00 de 04/12; retomada às 01:30 | 98.199 estabelecimentos no histórico, 41.800 ativos; 0 sumiços, 0 bloqueios; originais cifrados no COLD (cerca de 5,6 GB/mês, Drive com 4,9 TB livres) |
| **Geolocalização** (F1-08, DEV, 2026-11) | feita; refazer depois do backfill | 41.505 ativos: 63% no número exato, 15% no logradouro, 19% no CEP, 2% não localizados |
| **Classificação** (F1-09) | feita (segmentos v4, com indústria) | 41.809 ativos, 40.319 elegíveis; "outros" em 38% antes da indústria |
| **Território** (F1-10) | feito | 95,3% em setor censitário |
| **Ciclo 0 no LAB** (C0) | carregando 2026-11 (4 de 10 arquivos); pausado com o backfill | migrações 0105 e 0203 aplicadas no LAB sem erro |
| **Mapa OSM** (F1-11) | código pronto; download na janela de 04/12, 23:30 (rotina agendada) | 2 tentativas anteriores truncadas, registradas no ledger |
| **Consulta da cidade** (`estado_em`) | 0105 pronta, aplica depois do backfill | 528 s → 79 s com 12 meses, sem materializar |

## Piloto de 300 (ADR-011 e ADR-012)
Peças prontas e commitadas: verificador de sites (F2-02, 02b e 02c), Wikidata (F1-12), tecnologias (F3-01), protocolos de 16 segmentos (F3-02), motor de oportunidades (F3-03), amostra e métricas (F2-04), página do gabarito (F2-03, testada pelo operador) e orquestrador (F2-05).
Sequência: amostra do C0 → modo seco nos 300 → verificador nas **20 primeiras** (liberado pelo operador, emenda 3) → revisão com o operador → os 280 restantes → gabarito cego de 100 pelo operador → métricas (precisão, recall, cobertura, abstenção, por segmento).

## Agentes
| Quem | Agora |
|---|---|
| Gerente Claude | backfill, ciclo 0 e revisões; comanda Antigravity 3–5, T1, T2 e Pesquisador Codex |
| Gerente Codex | download do OSM na janela de 04/12, 23:30; comanda Bucha Codex e Antigravity 2 |
| Pesquisador Codex (conta Codex 1, GPT-6-Luna medium) | livre |

## Pendências com o operador
- **Revisar os 20 primeiros sites** verificados no piloto, junto com o Maestro.
- **Padrão-ouro:** rotular 100 estabelecimentos às cegas quando a amostra sair (página pronta).
- Guardar fora do PC as cópias de `.env.crypt`, `rclone.conf` e `google-oauth.txt` (o pendrive de 32 GB serve).
- Manter o PC na tomada e com a tampa aberta durante o backfill.

## Riscos abertos
- Instabilidade da Receita (timeouts sem bloqueio desde 04/12 00:00): retomar com calma, sem forçar.
- Disco C: com 19,6 GB livres (limiares na ADR-003).
- O DEV ainda está em WIN1252: recriar em UTF8 depois do backfill (F0-11).
- Isolamento de OPS só por banco e credencial, não por usuário do Windows (risco aceito, ADR-002).

Histórico das tarefas: `tasks/` e `docs/reviews/`. Decisões: `docs/DECISIONS.md`.

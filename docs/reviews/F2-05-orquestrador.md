# F2-05 — Revisão (Gerente Claude, 2026-12-04)

## Rodada 1: devolvida
3 testes passam, mas não são os da tarefa.
1. Faltam os testes pedidos: Postgres descartável (fixtures de `tests/test_schema_temporal.py`, 0105 aplicada), fluxo de 3 estabelecimentos (site confirmado, sem candidato, bloqueado por robots), falha simulada no 2º com retomada, modo seco. Sem eles, `record_observations` com o resultado do verificador e `site_tecnologias` nunca rodaram contra o esquema. Há `.venv` do projeto (`.venv/Scripts/python.exe`, `PYTHONPATH=".;tests"`).
2. O identificador da execução inclui o `--limite`: ensaiar com `--limite 10` e depois rodar tudo refaz as 10 coletas.
3. Modo seco grava `avaliado`, e `avaliado` conta como "validado" na telemetria. Nada foi verificado: use outro estado; "validado" é quem tem titularidade `confirmado` ou `provavel`.
4. `resultado.csv` não traz os estados (disponibilidade, titularidade, associação, funcionalidades), só um estado do orquestrador.
5. As oportunidades são calculadas e descartadas: só a contagem sai. Grave quais regras dispararam (com confiança e ids das observações).
6. `resumo.json`: contar também os estados das observações e os tipos de falha.

## Rodada 2: aceita, com uma correção minha
Os 6 pontos atendidos; ponta a ponta com Postgres descartável (3 passed). Corrigi: a raiz de evidência vinha do `.env.storage`, não do `--env` (agora `C:\ics\evidence\<env>`, como os importadores).
Limites conhecidos: estabelecimento interrompido no meio fica como `interrompido` e não é refeito; a telemetria por estabelecimento fica no SQLite de estado, o CSV não a traz; o comando precisa de `PYTHONPATH=.`.

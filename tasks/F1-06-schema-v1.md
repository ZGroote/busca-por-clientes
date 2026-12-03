# F1-06 — Schema v1 + catálogo Postgres (dono: Gerente Codex; após item 7 da F0-01b)
Leia ADR-001 (regras de migração), ADR-002 (roles), ADR-004 (proveniência), ADR-006 (catálogo), ADR-008 (LGPD) e docs/research/cnpj-layout.md.
Migrações SQL em db/migrations/, aplicadas nos 3 bancos, testadas em banco vazio. Mínimo para a Fase 1 — nada além:
- `ingestion_run` (fonte, url, coletado_em, método, sha256 da origem, bytes, versão do código (git sha), versão do schema, estado, erro).
- `establishment` — chave `cnpj` TEXT (14, alfanumérico); campos permitidos pela ADR-008; `pessoa_natural_relacionada bool`; `ingestion_run_id`. Histórico sem sobrescrever: tabela `establishment_version` (linha nova quando muda) ou `valid_from/valid_to` — escolha e justifique em 3 linhas.
- Coordenadas: coluna `geography(Point,4326)` + `geo_estado` (os 7 estados do AGENTS) + `geo_fonte`.
- `storage_object` e `storage_pack` (ADR-006) + classe `PostgresCatalog` implementando a interface de catálogo que já existe em `ics/storage.py` (não reescreva o StorageManager).
- `agent_task` (fila): id, tipo, alvo, prioridade, estado (estados do §12 do brief), tentativas, `lease_until` (tarefa presa volta à fila), resultado jsonb, timestamps. Uma função SQL ou Python de "pegar próxima" com `FOR UPDATE SKIP LOCKED`.
- `telemetry_event` (desenho do kit-telemetria: ts, tipo, tarefa_id, agente, execucao_id, métricas tipadas mais usadas + jsonb).
- `unaccent` + `pg_trgm` com índice trigram em razão social/nome fantasia (deduplicação depois).
Grants: `<amb>_owner` dono; `<amb>_app` só DML. Testes: migração do zero nos 3 bancos; PostgresCatalog passando os mesmos testes do catálogo SQLite (parametrize); fila com 2 workers concorrentes não pega a mesma tarefa; lease expirada volta.
Não commite. Reporte ao Maestro.

# F1-06 — Schema v1 + catálogo Postgres (dono: Gerente Codex; após item 7 da F0-01b)
Leia ADR-001 (regras de migração), ADR-002 (roles), ADR-004 (proveniência), ADR-009 (modelo temporal), ADR-006 (catálogo), ADR-008 (LGPD) e docs/research/cnpj-layout.md.
Migrações SQL em db/migrations/, aplicadas nos 3 bancos, testadas em banco vazio. Mínimo para a Fase 1 — nada além:
- `ingestion_run` (fonte, url, coletado_em, método, sha256 da origem, bytes, versão do código (git sha), versão do schema, estado, erro).
- **Modelo temporal da ADR-009 (leia inteira — substitui qualquer ideia de version/valid_from):** `establishment` (só identidade), `observation` append-only com trigger que bloqueia UPDATE/DELETE e grava só mudança, `establishment_seen`, view `establishment_current`, e uma função/consulta "estado em data X". Geolocalização como observação (`geography(Point,4326)` no valor ou coluna dedicada em observações de atributo `geo`).
- Teste obrigatório: importar 2 snapshots sintéticos (mês 1 e mês 2, com mudança de endereço, um CNPJ novo e um sumido) → `establishment_current` correto, estado em mês 1 reconstruído, nenhuma linha duplicada para atributo sem mudança, UPDATE pela role app falha.
- `storage_object` e `storage_pack` (ADR-006) + classe `PostgresCatalog` implementando a interface de catálogo que já existe em `ics/storage.py` (não reescreva o StorageManager).
- `agent_task` (fila): id, tipo, alvo, prioridade, estado (estados do §12 do brief), tentativas, `lease_until` (tarefa presa volta à fila), resultado jsonb, timestamps. Uma função SQL ou Python de "pegar próxima" com `FOR UPDATE SKIP LOCKED`.
- `telemetry_event` (desenho do kit-telemetria: ts, tipo, tarefa_id, agente, execucao_id, métricas tipadas mais usadas + jsonb).
- `unaccent` + `pg_trgm` com índice trigram em razão social/nome fantasia (deduplicação depois).
Grants: `<amb>_owner` dono; `<amb>_app` só DML. Testes: migração do zero nos 3 bancos; PostgresCatalog passando os mesmos testes do catálogo SQLite (parametrize); fila com 2 workers concorrentes não pega a mesma tarefa; lease expirada volta.
Não commite. Reporte ao Maestro.

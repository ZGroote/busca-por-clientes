# F1-06 — Schema v1 + catálogo Postgres (dono: Gerente Codex; após item 7 da F0-01b)
Leia ADR-001 (regras de migração), ADR-002 (roles), ADR-004 (proveniência), ADR-009 (modelo temporal), ADR-006 (catálogo), ADR-008 (LGPD) e docs/research/cnpj-layout.md.
Migrações SQL em db/migrations/, aplicadas nos 3 bancos, testadas em banco vazio. Mínimo para a Fase 1 — nada além:
- `ingestion_run` (fonte, url, coletado_em, método, sha256 da origem, bytes, versão do código (git sha), versão do schema, estado, erro).
**Dividida em duas, que podem correr em paralelo:**
- **F1-06a — núcleo temporal** (o mais importante do projeto; seu revisor mais cuidadoso): ADR-009 **inteira, incluindo a Rev. 3 (R1–R11), que prevalece** — `entity` (5 tipos), `observation` bitemporal (`valido_desde_min/max`, `registrado_em`), `verification`, `consolidated_attribute` + regra determinística lida de `config/resolution.toml` e `config/freshness.toml`, `snapshot` (com lacunas explícitas), `establishment_seen`, trigger de imutabilidade + `admin_audit` + `scripts/admin/` com override auditado, função `estado_em(data_mundo, conhecido_ate)`. Geolocalização como observação.
  Testes obrigatórios (sintéticos): (1) 2 meses com reconstrução do mês 1; (2) valor confirmado repetidamente sem mudança → 1 observação + N verificações, atualidade correta; (3) informação antiga descoberta depois (valido_desde antigo, registrado_em novo) → `estado_em(passado, conhecido_ate=antes)` não a vê, `conhecido_ate=agora` vê; (4) fontes conflitantes → ambas preservadas, consolidado pela autoridade com motivo; (5) ausente num snapshot; (6) retorno em snapshot posterior; (7) correção retroativa (`corrige_id`); (8) mudança de endereço com data efetiva desconhecida → janela entre snapshots, não a data do snapshot; (9) mudança de situação cadastral com data efetiva conhecida; (10) lacuna temporal → nenhuma observação inventada; (11) nenhuma consulta vaza informação registrada depois de `conhecido_ate`; (12) UPDATE/DELETE pela role app falha; override administrativo sem autorização falha, com autorização grava `admin_audit`; (13)–(20) conforme a Rev. 3 da ADR-009.
- **F1-06b — infraestrutura**: os itens abaixo (catálogo, fila, telemetria, trigram).

- `storage_object` e `storage_pack` (ADR-006) + classe `PostgresCatalog` implementando a interface de catálogo que já existe em `ics/storage.py` (não reescreva o StorageManager).
- `agent_task` (fila): id, tipo, alvo, prioridade, estado (estados do §12 do brief), tentativas, `lease_until` (tarefa presa volta à fila), resultado jsonb, timestamps. Uma função SQL ou Python de "pegar próxima" com `FOR UPDATE SKIP LOCKED`.
- `telemetry_event` (desenho do kit-telemetria: ts, tipo, tarefa_id, agente, execucao_id, métricas tipadas mais usadas + jsonb).
- `unaccent` + `pg_trgm` com índice trigram em razão social/nome fantasia (deduplicação depois).
Grants: `<amb>_owner` dono; `<amb>_app` só DML. Testes: migração do zero nos 3 bancos; PostgresCatalog passando os mesmos testes do catálogo SQLite (parametrize); fila com 2 workers concorrentes não pega a mesma tarefa; lease expirada volta.
Não commite. Reporte ao Maestro.

## Divisão de donos (Maestro)
- **F1-06a → Gerente Claude** (executores Codex T1/T2; revisão cruzada). Migrações numeradas `0100_*`–`0199_*`.
- **F1-06b → Gerente Codex**, depois da F0-01b. Migrações `0200_*`–`0299_*`.
- O executor de migrações (`scripts/infra/migrate.ps1` + `schema_migrations`, faixa `0000_*`) é da F0-01b/Gerente Codex. F1-06a usa o executor dele; se ainda não estiver pronto, desenvolva contra um banco descartável no cluster LAB+DEV (`ics_dev`), aplicando os .sql com psql na ordem, e integre quando o executor sair. Não editem os arquivos um do outro.

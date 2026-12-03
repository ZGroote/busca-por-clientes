# Decisões (ADRs)

Formato: contexto → decisão → consequências. Só o Maestro aprova; mudança exige nova ADR, não edição silenciosa.

## ADR-001 — Tudo local na V1 (2026-12-03, decisão do operador)
**Contexto.** Brief exige custo zero e operação local; Supabase free não comporta 3 ambientes nem evidências brutas.
**Decisão.** LAB, DEV e OPS locais em PostgreSQL + PostGIS nativo (sem Docker). Arquitetura portável para futura migração do OPS a Supabase/Postgres gerenciado.
**Consequências.**
- Só SQL/extensões padrão (PostGIS, pgcrypto). Proibido depender de Auth/Storage/Realtime/Edge Functions do Supabase.
- Migrações versionadas em SQL puro (`db/migrations/NNNN_nome.sql`), aplicadas igualmente nos 3 ambientes.
- Cada ambiente lê sua conexão de `.env.<amb>`; nenhum código tem host/porta fixos.
- Supabase, se usado, é camada opcional (consulta remota, sync de consolidados, painel). Indisponível → operação local segue.

## ADR-002 — Topologia: 2 clusters Postgres, 3 bancos (2026-12-03)
**Contexto.** Operador pede isolamento lógico **e** operacional, mas sem duplicar serviços à toa.
**Decisão.**
- Cluster **OPS** sozinho (porta 5433): banco `ics_ops`, role `ics_ops`. Reiniciar/quebrar DEV nunca derruba OPS.
- Cluster **LAB+DEV** (porta 5434): bancos `ics_lab` e `ics_dev`, roles `ics_lab`/`ics_dev` sem `CONNECT` cruzado.
- Binários portáteis (EDB zip + PostGIS bundle) em `C:\ics\pgsql`, dados em `C:\ics\data\{ops,labdev}`, escutando só em `127.0.0.1`.
- Evidências brutas fora do banco: `C:\ics\evidence\{lab,dev,ops}\` endereçadas por sha256; banco guarda só metadados + hash.
- Filas: tabela Postgres com `FOR UPDATE SKIP LOCKED`, uma por banco. Sem Redis/Celery até medição provar necessidade.
**Consequências.** 2 processos em vez de 3. Se LAB atrapalhar DEV, separa-se em 3º cluster (nova ADR).

## ADR-003 — Backups (2026-12-03)
**Decisão.** `pg_dump -Fc` diário por banco para `C:\ics\backups\<amb>\`, retenção 7 diários + 4 semanais. Teste de restauração semanal automatizado em banco descartável (restaura, conta linhas de tabelas-chave, apaga). Falha de restauração = incidente.
**Pendente.** Destino off-machine (disco externo/nuvem gratuita) — decidir com o operador; C: tem ~20 GB livres.

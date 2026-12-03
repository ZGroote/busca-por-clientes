# Decisões (ADRs)

Formato: contexto → decisão → consequências. Só o Maestro aprova; mudança exige nova ADR ou emenda datada, não edição silenciosa.

## ADR-001 — Tudo local na V1 (2026-12-03, decisão do operador)
**Contexto.** Brief exige custo zero e operação local. Operador decidiu LAB/DEV/OPS locais.
**Decisão.** PostgreSQL 17 + PostGIS nativo (sem Docker). Portável para Postgres gerenciado no futuro.
**Consequências.**
- Extensões permitidas: `postgis`, `pgcrypto`, `unaccent`, `pg_trgm`. Outras exigem emenda. Proibido depender de Auth/Storage/Realtime/Edge Functions do Supabase.
- Migrações em SQL puro `db/migrations/NNNN_nome.sql`, controladas por tabela `schema_migrations`, aplicadas igualmente nos 3 ambientes e testadas em banco vazio. Migrações **não** contêm `CREATE ROLE/DATABASE`, `OWNER TO` nem caminhos locais (Postgres gerenciado não tem superusuário) — isso fica em `scripts/infra/`.
- Conexão de cada ambiente só via `.env.<amb>`.
- **Emenda (F0-05):** OPS remoto contradiz "serviço externo indisponível não para a operação". Supabase só como réplica/publicação/consulta. Mover o banco primário exige nova ADR e transferência por dump/restore (não basta trocar `.env.ops`). Limites do Supabase free: **não verificado** com fonte; irrelevante enquanto tudo é local.

## ADR-002 — Topologia: 2 clusters Postgres, 3 bancos (2026-12-03)
**Decisão.**
- Cluster **OPS** sozinho (porta 5433): banco `ics_ops`. Cluster **LAB+DEV** (porta 5434): `ics_lab`, `ics_dev`. Sem `CONNECT` cruzado.
- Por banco, duas roles: `<amb>_owner` (dona do schema, roda migrações) e `<amb>_app` (só DML, usada pelos workers). Ninguém roda a aplicação como superusuário.
- Binários portáteis em `C:\ics\pgsql`, dados em `C:\ics\data\{ops,labdev}`, só `127.0.0.1`. Clusters sobem no logon do usuário (tarefa agendada), sem serviço Windows.
- Evidências brutas fora do banco: `C:\ics\evidence\{lab,dev,ops}\` por sha256; banco guarda metadados + hash.
- Filas: tabela Postgres + `FOR UPDATE SKIP LOCKED` + lease com expiração (tarefa presa volta à fila). Implementar só na Fase 1.
**Risco aceito na V1.** Todos os agentes rodam no mesmo usuário Windows, então o isolamento é de banco/credencial, não de SO: um agente poderia ler `.env.ops`. Mitigação: regra 11 do AGENTS. Usuário Windows separado para OPS fica para quando houver investigador de IA autônomo (exige aprovação do operador).

## ADR-003 — Backups (2026-12-03, emendada após F0-05)
**Decisão.**
- Diário: `pg_dump -Fc` por banco + `pg_dumpall --globals-only` por cluster + espelho incremental de `C:\ics\evidence\` → `C:\ics\backups\`. Retenção 7 diários + 4 semanais.
- Semanal: teste de restauração em banco descartável, comparando **contagem de linhas** das tabelas com a origem. Falha = incidente.
- Alerta se o último backup bom tiver > 26 h (PC desligado às 03:00 não pode passar em silêncio): checagem no logon.
- Limiar de disco: C: livre < 5 GB → importações e downloads param; < 2 GB → backup local para e alerta.
**Destino fora do C: (decisão do operador, 2026-12-03): Google Drive pessoal do operador.** O operador instalou o Google Drive para Desktop (unidade `G:`, modo streaming). Sem OAuth extra:
- Pasta destino configurável (`ICS_REMOTE_BACKUP_DIR`, ex.: `G:\Meu Drive\ics-backups`). O app do Drive cuida do upload e de retentativas.
- `rclone` (binário portátil, open source, `C:\ics\bin`) com remoto `crypt` apontando para essa pasta local: dumps e evidências são **criptografados antes de chegar ao Drive** (há dados de MEI/sócios — LGPD). Senha do crypt gerada localmente; o operador guarda uma cópia fora do PC — sem ela o backup remoto é inútil.
- O streaming do Drive usa cache no C: até concluir o upload: copiar só depois de checar o limiar de disco.
- `rclone copy` (nunca `sync`): apagar algo local não apaga o remoto. Retenção remota própria (30 diários + 12 mensais).
- Upload falhou ou Drive fora do ar → alerta, operação local segue (ADR-001).
- `rclone.conf` e senha do crypt ficam em `C:\ics\secrets\`, fora do repo.
- Teste de restauração mensal **a partir do Drive** (baixa, decifra, restaura em banco descartável).

## ADR-004 — Proveniência por registro (2026-12-03)
**Contexto.** §9/§25/§31: importar sem proveniência obriga reimportar.
**Decisão.** Todo dado de negócio aponta para uma linha de `ingestion_run` (fonte, URL, data de coleta, método, hash do arquivo/resposta, versão do código, versão do schema). Todo fato derivado guarda `estado` (os 7 do AGENTS), `ingestion_run_id` e, quando houver, `evidence_sha256`. Histórico não é sobrescrito: atualização = nova versão da linha.
**Consequência.** Entra na 1ª migração de negócio; nenhum importador sem isso.

## ADR-005 — Toda requisição externa passa por um módulo só (2026-12-03)
**Contexto.** §24.
**Decisão.** Um módulo Python `ics/fetch.py` (um arquivo, não um serviço): config por fonte (limites/min/hora/dia, timeout, intervalo mínimo), respeita `Retry-After`, backoff com jitter, suspende a fonte em CAPTCHA/403/429 repetido, conta bytes e requisições (tráfego para telemetria), grava cada resposta como evidência. Nenhum código chama `requests/httpx` direto.
**Consequência.** Pronto antes do 1º importador. Circuit breaker sofisticado, filas por fonte: depois, se a medição pedir.

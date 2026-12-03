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

## ADR-003 — Backups e recuperação (2026-12-03, reescrita com requisitos do operador)
**Contexto.** Operador disponibiliza 5 TB no Google Drive (já contratado, custo adicional zero) para backup/arquivo. Drive **nunca** é banco operacional; OPS fica 100% local. Indisponibilidade do Drive não pode parar nada.
**Decisão.**
- **Banco:** só `pg_dump -Fc` (comprimido, consistente) por banco + `pg_dumpall --globals-only` por cluster. **Nunca** copiar/sincronizar `C:\ics\data` com Postgres rodando.
- **Evidências:** já são endereçadas por sha256 (ADR-002) → deduplicação natural e backup incremental (só sobe hash novo). Gravadas comprimidas (`.gz`) pelo `fetch.py`. Só se guarda o que a licença da fonte permite (ADR-005/`docs/research/fontes.md`); dado pessoal segue a decisão LGPD pendente.
- **Checksums:** cada dump ganha `.sha256`; manifesto diário lista arquivos + hashes.
- **Cópia local independente** em `C:\ics\backups\` (sempre, antes de qualquer envio). Retenção local curta por causa do disco.
- **Cópia remota:** `rclone` (portátil, open source) direto na API do Drive — escopo OAuth `drive.file` (só enxerga o que ele criou) + remoto `crypt` por cima (**criptografado antes de sair da máquina**). `rclone copy`, nunca `sync`. Motivo de não usar a unidade G: do Drive para Desktop: ela mostra o arquivo antes do upload terminar (não detecta falha) e faz cache no C:. O app pode continuar instalado para o operador navegar.
- **Retenção configurável** em `.env.backup`: padrão local 3 diários + 2 semanais; remoto 30 diários + 12 mensais + 1 anual.
- **Verificação:** após cada envio `rclone cryptcheck` (compara hashes local×remoto). Semanal: restore-test local comparando contagem de linhas. Mensal: restore-test **a partir do Drive** em pasta/banco descartável.
- **Monitoramento** (`stats.ps1` → JSON): tamanho de bancos/evidências/backups, espaço livre C:, uso do Drive (`rclone about`), último envio ok, falhas de envio. Alerta: último backup local bom > 26 h, último envio remoto bom > 48 h, C: < 2 GB (backup local para), C: < 5 GB (importação para). Drive fora → alerta, operação segue.
- **Recuperação total em outro computador** (`docs/RECOVERY.md`): clonar repo → `setup.ps1` → configurar rclone (login + senha do crypt guardada pelo operador) → baixar → verificar sha256 → restaurar globals e dumps → evidências. Ensaio completo uma vez antes do piloto, em diretório e portas separados.
**Segredos.** Senha do crypt e `rclone.conf` em `C:\ics\secrets\` (fora do repo). Operador guarda cópia da senha do crypt fora do PC — sem ela não há recuperação. `.env.*` são regeneráveis pelo `setup.ps1`.

## ADR-004 — Proveniência por registro (2026-12-03)
**Contexto.** §9/§25/§31: importar sem proveniência obriga reimportar.
**Decisão.** Todo dado de negócio aponta para uma linha de `ingestion_run` (fonte, URL, data de coleta, método, hash do arquivo/resposta, versão do código, versão do schema). Todo fato derivado guarda `estado` (os 7 do AGENTS), `ingestion_run_id` e, quando houver, `evidence_sha256`. Histórico não é sobrescrito: atualização = nova versão da linha.
**Consequência.** Entra na 1ª migração de negócio; nenhum importador sem isso.

## ADR-005 — Toda requisição externa passa por um módulo só (2026-12-03)
**Contexto.** §24.
**Decisão.** Um módulo Python `ics/fetch.py` (um arquivo, não um serviço): config por fonte (limites/min/hora/dia, timeout, intervalo mínimo), respeita `Retry-After`, backoff com jitter, suspende a fonte em CAPTCHA/403/429 repetido, conta bytes e requisições (tráfego para telemetria), grava cada resposta como evidência. Nenhum código chama `requests/httpx` direto.
**Consequência.** Pronto antes do 1º importador. Circuit breaker sofisticado, filas por fonte: depois, se a medição pedir.

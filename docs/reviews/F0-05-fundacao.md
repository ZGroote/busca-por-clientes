# F0-05 — Revisão crítica da fundação
Gerente Claude, 2026-12-03. Base: leitura de `docs/brief/`, `AGENTS.md`, `docs/DECISIONS.md`, `STATUS.md`, `tasks/`. Nada foi executado ou testado. § = seção do brief.

## 1. Lacunas e contradições (Fase 0–1)
| § | Problema | Ação mínima |
|---|---|---|
| §24 | Gerenciador central de fontes ("nenhuma requisição externa ignorando esse componente") não está em AGENTS/ADRs. A Fase 1 já baixa dados. | Um módulo Python único, com limite, timeout, Retry-After e suspensão por fonte, antes do 1º importador. |
| §9, §25, §31 | AGENTS cita só 2 dos 7 estados. Nada exige fonte, data, método, hash e versões (schema, código) por registro. Importar sem isso obriga a reimportar. | ADR de proveniência antes da 1ª migração de negócio. |
| §13, §22 | Telemetria "desde o primeiro dia": F0-04 só inspeciona um kit; ninguém registra os tokens e o tempo gastos agora. | Log simples por tarefa já; valor sem medição = "indisponível". |
| §2, §18, §30 | Fase 0 exige verificar limites dos provedores, termos de automação e o funcionamento do Maestri. Não há tarefa para isso. | Abrir tarefa. |
| §14, §26 | Buchas leem conteúdo externo com shell e disco sem restrição declarada; §14 veda comandos arbitrários a investigadores. AGENTS não diz em que ambiente cada agente pode escrever. | Regra no AGENTS agora; restrição técnica antes de haver investigador de IA. |
| §17, §33 | AGENTS omite as aprovações humanas (publicação externa, credenciais, irreversíveis, permissões) e a proibição de alterar métricas ou apagar falhas. | Duas regras novas. |
| §6 | F0-03 não pede frequência de atualização, confiabilidade, permissão de armazenamento nem estado operacional. | Completar na revisão da entrega. |
| §5, §18 | A Fase 1 inclui georreferenciamento e nenhuma tarefa trata dele. O Nominatim público não deve ser presumido apto a lote; CNEFE/IBGE é candidato (ambos **não verificados**). | Incluir em F0-03. |
| §2 (LGPD) | Sem decisão sobre guardar telefone, e-mail ou nome de MEI/sócio (retenção, minimização). | Decidir após F0-02, antes de importar. |
| §20, §21 | Faltam critérios de sucesso, arquitetura e riscos consolidados. | Curtos; ver §3 abaixo. |

Inconsistência interna: `STATUS.md` define F0-05 como revisão de F0-02..04 com "comentários no próprio arquivo"; `tasks/F0-05.md` define revisão da fundação, e AGENTS proíbe editar arquivo alheio em uso. Corrigir o STATUS e gravar revisões em `docs/reviews/`.

## 2. Riscos das ADRs
**ADR-002 (topologia)**
- Isolamento só no banco: agentes rodando no mesmo usuário Windows leem `.env.ops` e os diretórios de dados. `REVOKE CONNECT` não atende §26. Registrar como risco aceito ou usar outro usuário Windows para OPS (exige aprovação).
- A ADR não separa role dona/migradora de role de execução. A aplicação não deve ser superusuária nem dona do schema.
- Sem serviço Windows, os clusters não voltam após reboot e nenhuma tarefa de F0-01 os inicia no logon.
- Faltam filas por ambiente com recuperação de tarefa presa: `SKIP LOCKED` sozinho não faz isso quando o worker grava "em execução" e morre (§12). Não é para implementar agora.

**ADR-003 (backup)**
- **Evidências brutas não têm backup.** O dump guarda só o hash; perdido o disco ou a pasta, §31 falha.
- Dumps no mesmo C: dos dados: falha do disco leva ambos. Definir destino externo antes da 1ª importação não reproduzível.
- `pg_dump` não salva roles; falta `pg_dumpall --globals-only` ou prova de que o `setup.ps1` os recria.
- Tarefa às 03:00 com o PC desligado ou sem logon pode simplesmente não rodar. Exigir alerta se o último dump tiver mais de 26 h.
- ADR pede contar **linhas**; F0-01 pede contar **tabelas**. Prevalece a ADR.
- C: com ~20 GB: não há limiar de espaço que pare importação ou backup. Disco cheio derruba o Postgres. Definir o limiar.
- O operador pede monitorar **tráfego**; `stats.ps1` não mede. Contar bytes no módulo de fontes.

**ADR-001 (portabilidade)**
- A lista "PostGIS, pgcrypto" exclui `unaccent` e `pg_trgm`, úteis à deduplicação da Fase 1. Ampliar por ADR.
- Migrações "SQL puro" sem executor nem tabela de controle definidos, e sem teste em banco vazio.
- Em Postgres gerenciado não há superusuário: migrações não podem conter `CREATE ROLE/DATABASE`, `OWNER TO ics_ops` ou caminhos locais. Versões de PG17/PostGIS e o schema das extensões no Supabase: **não verificados**.
- Mover o OPS para um banco remoto contradiz "serviço externo indisponível não interrompe a operação". Só é compatível como réplica ou publicação; a migração do banco primário exige nova ADR.
- "Trocar `.env.ops` + migrar" cria um banco vazio; falta a transferência dos dados (dump/restore).
- "Supabase free não comporta" está sem fonte nem data.

## 3. Não fazer ainda
- FastAPI, painel, MapLibre, DuckDB/Parquet, Redis/Celery, Docker.
- Ollama, investigadores de IA, protocolos por segmento, motor de oportunidades.
- Registro de agentes em banco, golden dataset completo, circuit breaker sofisticado.
- Os ~27 documentos de §20/§32 como arquivos vazios: criar cada um quando houver conteúdo.
- Réplica, WAL/PITR, sync com Supabase, 3º cluster.

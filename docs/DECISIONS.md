# Decisões (ADRs)

Formato: contexto → decisão → consequências. Só o Maestro aprova; mudança exige nova ADR ou emenda datada, não edição silenciosa.

## ADR-001 — Tudo local na V1 (2026-12-03, decisão do operador)
**Contexto.** Brief exige custo zero e operação local. Operador decidiu LAB/DEV/OPS locais.
**Decisão.** PostgreSQL 17 + PostGIS nativo (sem Docker). Portável para Postgres gerenciado no futuro.
**Consequências.**
- Extensões permitidas: `postgis`, `pgcrypto`, `unaccent`, `pg_trgm`. Outras exigem emenda. Proibido depender de Auth/Storage/Realtime/Edge Functions do Supabase.
- Migrações em SQL puro `db/migrations/NNNN_nome.sql`, controladas por tabela `schema_migrations`, aplicadas igualmente nos 3 ambientes e testadas em banco vazio. Migrações **não** contêm `CREATE ROLE/DATABASE`, `OWNER TO` nem caminhos locais (Postgres gerenciado não tem superusuário) — isso fica em `scripts/infra/`.
- Conexão de cada ambiente só via `.env.<amb>`, guardado em `C:\ics\secrets\` (`ICS_SECRETS_DIR`), **nunca no repo**: a pasta do repo é sincronizada pelo Google Drive para Desktop (descoberto em F0-07) e segredo ali vazaria sem cifra.
- **Emenda (F0-05):** OPS remoto contradiz "serviço externo indisponível não para a operação". Supabase só como réplica/publicação/consulta. Mover o banco primário exige nova ADR e transferência por dump/restore (não basta trocar `.env.ops`). Limites do Supabase free: **não verificado** com fonte; irrelevante enquanto tudo é local.

## ADR-002 — Topologia: 2 clusters Postgres, 3 bancos (2026-12-03)
**Decisão.**
- Cluster **OPS** sozinho (porta 5433): banco `ics_ops`. Cluster **LAB+DEV** (porta 5434): `ics_lab`, `ics_dev`. Sem `CONNECT` cruzado.
- Por banco, duas roles: `<amb>_owner` (dona do schema, roda migrações) e `<amb>_app` (só DML, usada pelos workers). Ninguém roda a aplicação como superusuário.
- Binários portáteis em `C:\ics\pgsql`, dados em `C:\ics\data\{ops,labdev}`, só `127.0.0.1`. Clusters sobem no logon do usuário (tarefa agendada), sem serviço Windows.
- Evidências brutas fora do banco, por sha256 — camadas HOT/COLD definidas na ADR-006.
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

## ADR-006 — Armazenamento em camadas: HOT local, COLD no Drive (2026-12-03, decisão do operador; substitui o trecho de evidências da ADR-002/003)
**Contexto.** C: tem ~20 GB livres (medido 2026-12-03); operador tem 5 TB no Google Drive. Drive passa a ser armazenamento principal de longo prazo, não só backup.
**Decisão.**
- **HOT (local, `C:\ics`):** bancos Postgres (mínimos), índices, filas, investigações em andamento, cache LRU, temporários, catálogo de objetos remotos. Nunca arquivo ativo de banco no Drive/G:.
- **COLD (Drive, via rclone `drive.file` + `crypt` — tudo cifrado):** evidências brutas, HTML, screenshots, investigações históricas, relatórios, recortes de bases públicas, Parquet, telemetria histórica, backups.
- **Storage Manager** = módulo Python `ics/storage.py` + CLI (não é serviço):
  - Orçamento local configurável em `.env.storage` (padrão inicial: total ICS ≤ 6 GB — banco ≤ 3, cache ≤ 2, temp ≤ 1; e nunca deixar C: < 5 GB livres). Revisar após medir o piloto.
  - Objetos endereçados por sha256 (dedup). Pequenos arquivos **não** sobem soltos: são agrupados em **pacotes** ZIP (compressão por entrada, acesso aleatório) por `cidade/categoria/período/lote`, alvo ~256 MB por pacote.
  - Catálogo no Postgres: `storage_object(sha256, tamanho, pacote, local|cold|ambos, verificado_em, reproduzivel bool)` e `storage_pack(id, caminho_remoto, sha256, tamanho, enviado_em, verificado_em)`.
  - Upload incremental e retomável (rclone copy é idempotente; pacote só é "enviado" após `cryptcheck`/hash conferir). **Exclusão local só depois de verificado no remoto.**
  - Recuperação sob demanda: baixa o pacote para o cache; cache com despejo LRU pelo orçamento.
  - Monitoramento: uso local por camada, cota do Drive (`rclone about`), falhas de envio, fila de envio, bytes sem redundância. Orçamento estourado → suspende coleta/importação (não apaga nada sem verificação).
- **Bases públicas nacionais:** nunca guardar a base inteira localmente. Processar em streaming e filtrar território; guardar só o recorte + hash/URL do arquivo de origem (reproduzível).
- **Arquivo ≠ backup.** Objeto só no Drive tem **uma** cópia. Dados reproduzíveis (bases públicas, derivados) aceitam cópia única. Dados **irreproduzíveis** (evidência bruta, histórico de investigação, telemetria) só no Drive = **risco registrado**: sem 2ª cópia independente a R$ 0 hoje. Mitigação: pacotes write-once (automação nunca apaga do COLD), lixeira/versões do Drive, KPI "bytes irreproduzíveis sem redundância". Segunda cópia (ex.: HD externo) fica como decisão futura do operador.
- **KPI:** armazenamento por estabelecimento validado (HOT e COLD separados) entra junto com tokens, CPU, GPU e RAM (§22, CEV).

## ADR-007 — Automação autorizada e adaptadores por provedor (2026-12-03, decisão do operador)
**Contexto.** F0-06 encontrou incerteza contratual na automação de Claude/Codex por assinatura. Operador autorizou execução autônoma e coordenação via Maestri, ciente dos riscos (cota, suspensão), mantendo a hierarquia.
**Decisão.**
- Coordenação de desenvolvimento via Maestri: **autorizada**. Não pedir aprovação de novo para o que já está autorizado.
- Pipeline operacional (OPS) chama IA só por **adaptadores independentes** `ics/providers/<nome>.py` com interface única (`run(task) -> result + usage`), modelo **sempre explícito**, limites por execução (tokens, tempo, tentativas) e registro de uso.
- Estado inicial dos adaptadores no OPS: `local` (Ollama/afins, quando houver) **habilitado**; `antigravity` headless (`agy -p`, permitido pelos termos — F0-06) **habilitado**; `claude` e `codex` por assinatura **desabilitados** (autorização não estabelecida — incerteza registrada em `docs/research/provedores.md`). Habilitar exige evidência de permissão ou API key (que custa — fora do orçamento).
- Provedor indisponível → tarefas ficam na fila persistente; componentes determinísticos seguem.
- Proibido: evasão de bloqueio/limite, troca de conta para fugir de cota, modelo implícito.
- Obrigatórios mantidos: R$ 0, controle determinístico de consumo, isolamento LAB/DEV/OPS, credenciais protegidas, integridade, telemetria integral, limites de execução, registro de incidentes (`docs/INCIDENTS.md`).
- **Emenda 1 (2026-12-03, achado de F1-04, testado com isca):** `agy` lê arquivos fora do diretório de trabalho mesmo com `--sandbox`, cwd vazio e `--settings` restritivo. Com conteúdo externo (site malicioso → prompt injection) ele poderia ler `C:\ics\secrets`. Portanto:
  - adaptador `antigravity` **desabilitado** no OPS (`config/providers.toml`); reabilitar só com isolamento real (usuário Windows sem acesso a `C:\ics\secrets` e aos dados — exige ação do operador).
  - **Regra de arquitetura:** IA que lê conteúdo externo roda **sem ferramentas** (texto entra, JSON sai) — busca, leitura de disco e rede são sempre do código determinístico (`fetch.py`). Candidato: modelo local sem ferramentas.
  - O mesmo risco vale para agentes de desenvolvimento que navegam na web (buchas Antigravity, Claude, Codex) — risco aceito na fase de desenvolvimento pelo ADR-002; mitigação: segredos de valor baixo (Postgres só em 127.0.0.1) e o `rclone.conf` com escopo `drive.file`.

## ADR-008 — LGPD: minimização na importação do CNPJ (2026-12-03, padrão do Maestro; operador pode revisar)
**Contexto.** Base da Receita mistura dado de empresa com dado de pessoa natural (MEI/empresário individual: nome na razão social; sócios: nome + CPF mascarado; e-mail/telefone de quem cadastrou). Operador não decidiu; brief manda respeitar LGPD e proíbe contato com empresas na V1.
**Decisão (V1).**
- **Importar:** CNPJ (texto), razão social, nome fantasia, natureza jurídica, porte, situação cadastral e datas, CNAE principal/secundários, endereço comercial, município, opção Simples/MEI.
- **Não importar:** tabela de sócios (nomes, CPF mascarado, qualificação), e-mail e telefones do cadastro. Não servem à análise de presença digital da V1 e não haverá contato. Canais comerciais públicos vêm depois, de sites, como evidência.
- Registros de MEI/empresário individual marcados `pessoa_natural_relacionada = true` (razão social contém nome de pessoa): não aparecem em relatórios públicos/painel compartilhado sem revisão.
- Recorte bruto de São Carlos (linhas filtradas da Receita) vai ao COLD cifrado; o HOT guarda só os campos acima.
**Consequência.** Reverter (importar e-mail/telefone/sócios) exige nova ADR com finalidade declarada.

## ADR-009 — Modelo temporal: observações imutáveis (2026-12-03, pedido do operador; detalha a ADR-004)
**Contexto.** Daqui a anos queremos reconstruir o estado aproximado da economia comercial de uma cidade em qualquer data: endereço, categoria, aberturas/encerramentos, matriz/filiais, tecnologias, localização, oferta, com origem e confiança. Histórico não se recupera retroativamente.
**Decisão.**
- **Identidade estável** em `establishment`: `cnpj` (texto, alfanumérico), `cnpj_basico`, `cnpj_ordem`, `matriz_filial`. Relação matriz↔filiais sai de `cnpj_basico` (não precisa tabela própria). Nada mutável mora aqui.
- **Todo atributo mutável é uma observação** em `observation`, **append-only**: `id, cnpj, atributo, valor jsonb, valido_em` (data a que a fonte se refere — ex.: mês do snapshot da Receita, data do evento cadastral), `observado_em` (quando coletamos), `ingestion_run_id, evidence_sha256, estado` (7 estados), `confianca, protocolo_versao, extrator_versao`.
  - Grava só quando o valor **muda** em relação à última observação daquele atributo na mesma fonte (evita 1 linha/mês/atributo sem mudança).
  - `UPDATE`/`DELETE` revogados da role `_app` e bloqueados por trigger. Correção = nova observação que referencia a anterior (`corrige_id`).
- **Presença por snapshot:** `establishment_seen(cnpj, ingestion_run_id)` registra que o registro existia naquele snapshot — permite datar desaparecimentos sem inferir encerramento (encerramento só com situação cadastral observada).
- **Snapshots brutos** de cada importação (recorte do território) vão ao COLD cifrado: qualquer ponto do histórico pode ser reprocessado com extratores novos (ADR-006).
- **Estado atual = view** (`establishment_current`, última observação por atributo). Eventos (abertura, encerramento, mudança de endereço/CNAE, adoção de tecnologia) são **consultas derivadas**, nunca a fonte primária.
- **Tecnologia/oferta:** "abandono" exige observação positiva de ausência com protocolo que sabe detectar; não ter achado = `não localizado`, nunca "abandonou".
- **Geolocalização** também é observação (fonte, método, precisão), não coluna sobrescrevível.
**Consequência.** F1-06 implementa isto no lugar de `establishment_version`/`valid_from`. Consultas "como era em AAAA-MM" = última observação com `valido_em <= data`.
- **Emenda 2 (2026-12-03):** o operador conectou um portal do chatgpt.com (navegador) como conselheiro. Os termos da OpenAI proíbem extração automática/programática de saídas pela interface web (`docs/research/provedores.md`, O1) → pela regra do próprio operador ("manter desabilitadas integrações cuja autorização não esteja estabelecida"), o Maestro **não** automatiza o portal. Segunda opinião da família GPT vem pelo Codex CLI (automação documentada) ou por consulta manual do operador.

# Decisões (ADRs)

Formato: contexto → decisão → consequências. Só o Maestro aprova; mudança exige nova ADR ou emenda datada, não edição silenciosa.

## ADR-001 — Tudo local na V1 (2026-12-03, decisão do operador)
**Contexto.** Brief exige custo zero e operação local. Operador decidiu LAB/DEV/OPS locais.
**Decisão.** PostgreSQL 17 + PostGIS nativo (sem Docker). Portável para Postgres gerenciado no futuro.
**Consequências.**
- Extensões permitidas: `postgis`, `pgcrypto`, `unaccent`, `pg_trgm`. Outras exigem emenda. Proibido depender de Auth/Storage/Realtime/Edge Functions do Supabase.
- Migrações em SQL puro `db/migrations/NNNN_nome.sql`, controladas por tabela `schema_migrations`, aplicadas igualmente nos 3 ambientes e testadas em banco vazio. Migrações **não** contêm `CREATE ROLE/DATABASE`, `OWNER TO` nem caminhos locais (Postgres gerenciado não tem superusuário) — isso fica em `scripts/infra/`.
- **Promoção de migrações (2026-12-03):** aplicar primeiro só em `ics_dev`; `ics_lab` depois de revisada; `ics_ops` **só com OK do Maestro**. O executor recusa migração cujo arquivo mudou depois de aplicada (hash diferente) e nunca aplica em OPS por padrão (exige `-Env ops` explícito).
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

**Cliente OAuth próprio (2026-12-03).** O rclone usa o cliente OAuth `ics-rclone` do operador (projeto Google Cloud próprio, app publicado "em produção", só o escopo `drive.file`, política em `docs/PRIVACY.md`). O ID e a chave secreta ficam em `C:\ics\secrets\google-oauth.txt`. O cliente compartilhado do rclone foi abandonado: ele estava sendo desligado e batia no limite de uso. Com `drive.file`, cada cliente só vê os arquivos que ele mesmo criou; por isso, ao trocar de cliente, os arquivos do cliente antigo foram apagados (eram só cópias) e reenviados. Recuperação em outro PC: além de `rclone.conf` e `.env.crypt`, levar `google-oauth.txt`. **Não** trocar de cliente OAuth sem migrar os arquivos.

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
- **Emenda 2 (2026-12-03):** o operador conectou um portal do chatgpt.com (navegador) como conselheiro. Os termos da OpenAI proíbem extração automática/programática de saídas pela interface web (`docs/research/provedores.md`, O1) → pela regra do próprio operador ("manter desabilitadas integrações cuja autorização não esteja estabelecida"), o Maestro **não** automatiza o portal. Segunda opinião da família GPT vem pelo Codex CLI (automação documentada) ou por consulta manual do operador.
  - **Revisão (2026-12-03, decisão do operador):** operador autorizou o uso do portal mesmo assim, assumindo o risco à própria conta. Uso restrito: consultas pontuais de conselho/segunda opinião pelo Maestro, nunca em volume nem no pipeline; nada de segredos, dados pessoais ou dados de empresas nas perguntas — só arquitetura e decisões já públicas no repo.

## ADR-008 — LGPD: minimização na importação do CNPJ (2026-12-03, padrão do Maestro; operador pode revisar)
**Contexto.** Base da Receita mistura dado de empresa com dado de pessoa natural (MEI/empresário individual: nome na razão social; sócios: nome + CPF mascarado; e-mail/telefone de quem cadastrou). Operador não decidiu; brief manda respeitar LGPD e proíbe contato com empresas na V1.
**Decisão (V1).**
- **Importar:** CNPJ (texto), razão social, nome fantasia, natureza jurídica, porte, situação cadastral e datas, CNAE principal/secundários, endereço comercial, município, opção Simples/MEI.
- **Não importar:** tabela de sócios (nomes, CPF mascarado, qualificação), e-mail e telefones do cadastro. Não servem à análise de presença digital da V1 e não haverá contato. Canais comerciais públicos vêm depois, de sites, como evidência.
- Registros de MEI/empresário individual marcados `pessoa_natural_relacionada = true` (razão social contém nome de pessoa): não aparecem em relatórios públicos/painel compartilhado sem revisão.
- Recorte bruto de São Carlos (linhas filtradas da Receita) vai ao COLD cifrado; o HOT guarda só os campos acima.
**Consequência.** Reverter (importar e-mail/telefone/sócios) exige nova ADR com finalidade declarada.

**Emenda 1 (2026-12-03): domínio do e-mail cadastral.** Para descobrir o site sem buscadores (termos/robots vetam), o importador passa a guardar **só o domínio** do e-mail da Receita, nunca a parte local, e descarta os provedores gratuitos e de massa (lista versionada em `config/email_dominios_livres.txt`: gmail, hotmail, outlook, live, yahoo, uol, bol, terra, ig, icloud etc.). Atributo `dominio_email`, só como **pista** para o piloto (estado `provável` até a verificação do site). Vale do momento da implantação em diante; meses já importados não são reprocessados. O operador pode revogar. RDAP do registro.br: não usar (o aviso proíbe uso comercial/publicidade).

## ADR-009 — Modelo temporal bitemporal (2026-12-03, rev. 2 com requisitos do operador; detalha a ADR-004)
**Contexto.** Reconstruir, anos depois, (a) o estado estimado da economia comercial numa data e (b) o que o sistema sabia numa data. Histórico não se recupera retroativamente. Não implementar inteligência econômica agora — só não impossibilitá-la.

**1. Identidade (nada mutável aqui).** Tabela `entity(id, tipo, chave_natural)` com tipos distintos — `pessoa_juridica` (chave: CNPJ básico), `estabelecimento_cadastral` (chave: CNPJ 14, alfanumérico), `unidade_fisica` (lugar observado; sem chave natural, criada por evidência), `marca`, `grupo_empresarial`. **CNPJ ≠ unidade física**: um CNPJ pode não ter unidade física (virtual/domiciliar), uma unidade pode abrigar vários CNPJs, uma marca abrange várias unidades. Matriz/filial **não** é identidade: é observação (a matriz pode ser transferida). V1 popula só `pessoa_juridica` e `estabelecimento_cadastral`; os demais tipos existem para não exigir migração destrutiva depois.

**2. Observações bitemporais, append-only.** `observation(id, entity_id, atributo, valor jsonb, fonte, ...)` com dois eixos:
- **Tempo de validade (mundo real):** `valido_desde_min`, `valido_desde_max` — janela de incerteza de quando o valor passou a valer. Igual quando a fonte dá a data efetiva (ex.: data da situação cadastral); quando só sabemos que mudou entre dois snapshots, a janela é (último snapshot com valor antigo, primeiro com valor novo]. **Data do snapshot nunca é tratada como data efetiva.** Fim da validade = início da próxima observação da mesma fonte/atributo (derivado, não gravado).
- **Tempo de conhecimento (sistema):** `registrado_em` (quando o sistema soube; imutável). Informação antiga descoberta depois = `valido_desde` antigo com `registrado_em` novo.
- Mais: `ingestion_run_id, evidence_sha256 | evidence_ref, estado` (7 estados), `confianca, precisao, protocolo_versao, extrator_versao, corrige_id`.
- Grava observação só quando o valor **muda** para aquela (entidade, atributo, fonte).
- Relações (estabelecimento→pessoa jurídica, →unidade física, →marca, →grupo; matriz/filial) são observações com atributo de relação e `valor = entity_id` alvo — mesma bitemporalidade.

**3. Verificações.** Confirmar sem mudança gera evento compacto `verification(id, observation_id, verificado_em, fonte, protocolo_versao, resultado: confirmado|divergente|nao_localizado|falha, evidence_ref, ingestion_run_id)`. **Atualidade** = idade da última verificação `confirmado`, comparada a um prazo por atributo (`config/freshness.toml`); passou do prazo → `desatualizado` na leitura, mesmo que o valor não tenha mudado.

**4. Conflitos.** Observações conflitantes de fontes diferentes **coexistem**. Valor consolidado = função **determinística e versionada** (`config/resolution.toml`): por atributo, ordem de autoridade das fontes; desempate por validade temporal aplicável, precisão, confiança, evidência, atualidade — nesta ordem, configurável. Resultado em `consolidated_attribute(entity_id, atributo, valor, observation_id_escolhida, regra_versao, motivo, conflito bool, calculado_em)` — derivado, recalculável, nunca fonte primária. "Mais recente" não vence por ser mais recente.

**5. Presença e lacunas.** `snapshot(id, fonte, referencia (mês), layout_versao, manifesto_sha256, obtido_em, cobertura)` e `establishment_seen(entity_id, snapshot_id)`. Ausente num snapshot ≠ encerrado (encerramento só por situação cadastral observada); retorno posterior é registrado normalmente. **Lacunas** (meses sem snapshot) ficam explícitas na tabela `snapshot`; nenhuma observação é inventada dentro delas — a janela de incerteza simplesmente atravessa a lacuna.

**6. Imutabilidade controlada.** Role `_app` e agentes operacionais: sem `UPDATE/DELETE` em `observation`, `verification`, `snapshot`, `establishment_seen` (grant + trigger). Exceção administrativa (privacidade/LGPD, segurança, retenção, restauração, migração): só a role `_owner`, via `scripts/admin/` que exige motivo e autorização registrada, setando `ics.admin_override`; o trigger permite e grava `admin_audit(quem, quando, motivo, autorizado_por, tabela, ids, antes jsonb)`. Agentes nunca recebem credencial `_owner`.

**7. Consultas.** `estado_em(data_mundo, conhecido_ate default now())`: para cada (entidade, atributo), observações com `registrado_em <= conhecido_ate` e `valido_desde_max <= data_mundo` (ou janela contendo a data, marcada `incerto`), resolvidas pela regra do item 4. **Sem vazamento de futuro**: nada registrado depois de `conhecido_ate` entra.

**8. Inteligência econômica futura (não implementar).** O modelo acima já permite calcular nascimento/encerramento, sobrevivência por segmento, mobilidade (endereço/geo ao longo do tempo), densidade e especialização territorial (geo + CNAE + data), expansão de redes (relações com marca/grupo), adoção tecnológica (observações de tecnologia + verificações) e transições de CNAE. Condições a manter: identidade estável, CNAE/endereço/geo/situação como observações, snapshots e lacunas explícitos, nunca apagar.

**9. Snapshots originais.** Preservar no COLD, quando a licença permitir e for viável, cada snapshot bruto usado (com manifesto, sha256, data de referência e `layout_versao`). Para o histórico nacional completo, decidir após F0-09 (volume/tráfego).

**Rev. 3 (2026-12-03) — correções após segunda opinião (ChatGPT, consultado com autorização do operador). Prevalece sobre os itens acima onde divergir.**
- **R1 Tempo de conhecimento = publicação do lote.** `now()` no Postgres é o início da transação: uma importação longa pareceria conhecida antes de terminar. Visibilidade por `ingestion_run.publicado_em` (gravado ao concluir o lote, `clock_timestamp()`); observação só existe para `conhecido_ate >= publicado_em` do seu lote. `registrado_em` fica como informação, não como critério.
- **R2 Ordem obrigatória de `estado_em(data_mundo, conhecido_ate)`:** (1) recorte do conhecimento (só lotes publicados até `conhecido_ate`, inclusive correções/verificações); (2) aplicar correções conhecidas (`corrige_id` substitui a alvo **a partir da publicação da correção** — antes disso a original vale); (3) reconstruir validade (fim = início da próxima observação **visível no recorte**); (4) resolver conflitos com a **versão da regra vigente em `conhecido_ate`**; (5) atualidade calculada contra `conhecido_ate`, nunca `now()`. Dois modos nomeados: `retrospectivo` (conhecido_ate = agora) e `contemporaneo` (reprodução fiel do que se sabia).
- **R3 Incerteza devolve candidatos.** `min < data < max` → `incerto` com **os dois valores possíveis** (antigo e novo). `data >= max` → valor novo, certo (`max` é quando ele foi observado). `min` nulo (1ª observação) → antes de `max` o valor novo não vale e o anterior é `desconhecido`; não há candidato antigo inventado.
- **R4 Primeira observação.** `valido_desde_min` NULL = limite inferior desconhecido. Primeira detecção ≠ nascimento (nascimento só por `data_inicio_atividade` da fonte).
- **R5 Deduplicação.** Nova observação quando muda valor **ou** data efetiva **ou** estado **ou** precisão; senão, verificação. Para atributos da Receita, a presença em `establishment_seen` já é a verificação (não gravar verificação por atributo).
- **R6 Multivalorados e compostos.** CNAEs secundários, marcas e vínculos simultâneos: valor é **conjunto ordenado** (array); mudar o conjunto = nova observação. Endereço é **um atributo composto** (logradouro, número, bairro, CEP, município, UF) para não consolidar partes incompatíveis; coordenada é observação própria ligada ao endereço de origem.
- **R7 Ausência semântica.** Valor nulo sempre acompanha `ausencia`: `desconhecido | nao_informado | nao_aplicavel | removido | inexistente`.
- **R8 Saída do território ≠ sumiço.** O arquivo da Receita é nacional: o filtro de streaming pega `MUNICIPIO=7079` **ou** CNPJ já conhecido. Empresa conhecida que aparece em outro município = observação de mudança de endereço, não desaparecimento. Ausência só é registrada quando o CNPJ some do arquivo nacional.
- **R9 Tipos e integridade.** Relações em coluna FK `valor_entity_id`; coordenadas em `geometry(Point,4326)`; demais em jsonb validado por atributo. CNPJ `text` normalizado com check. Sem particionamento na V1 (só com benchmark). Concorrência: chave de idempotência `(ingestion_run_id, entity_id, atributo, fonte)` + lock por (entidade, atributo, fonte).
- **R10 Imutabilidade real.** Revogar também `TRUNCATE`. Sessão com variável não é autorização: o override exige linha em `admin_authorization` (motivo, autorizado_por, escopo, expira_em) e o `admin_audit` é exportado append-only ao COLD (cópia independente — o dono do banco pode desligar trigger; a proteção real é agentes nunca terem `_owner`). Exclusão por privacidade grava no audit **hash** do conteúdo removido, nunca o conteúdo.
- **R11 Simplificações V1.** Resolução de conflitos = precedência fixa por atributo, versionada (sem pesos). `confianca` categórica derivada do estado (sem nota numérica). `consolidated_attribute` só como cache do estado atual. Tipos `unidade_fisica/marca/grupo` existem em `entity` mas sem coleta. Mantidos: dois eixos temporais, janelas de incerteza, correções append-only, evidência, cobertura, fonte.
- **R12 Mesma fonte, publicação mais recente vence (2026-12-03, achado no B1).** Para uma mesma fonte e atributo, a escolha entre observações candidatas (`publicado_em <= conhecido_ate` e já válidas em `data_mundo`, R3) ordena por **`publicado_em` decrescente**, e só depois por data efetiva. Uma data efetiva retroativa vale no eixo do mundo, a partir dela; no eixo do conhecimento, vale a partir da publicação. Consulta com `conhecido_ate` anterior continua vendo o valor antigo. Não se cria linha de correção: a própria ordem resolve, e correções (R10) ficam para erro humano/administrativo. Incerteza (R3) é avaliada sobre a observação vencedora; se ela é incerta em `data_mundo`, os candidatos são ela e a vencedora anterior. A precedência **entre fontes** (R11) continua aplicada depois, sobre o vencedor de cada fonte. O importador compara com `estado_em(hoje, hoje)` por esta regra; com ela, valor igual ao vigente não é regravado.
- **Testes adicionais na F1-06a:** (13) data dentro da janela devolve os dois candidatos; (14) correção publicada depois não aparece em `contemporaneo` anterior; (15) atualidade relativa a `conhecido_ate`; (16) lote longo não é visível antes de publicado; (17) empresa conhecida em outro município = mudança de endereço, não sumiço; (18) CNAE secundário como conjunto; (19) TRUNCATE pela app falha; (20) exclusão por privacidade não copia o conteúdo para o audit.

## ADR-010 — Backfill histórico da Receita, cedo (2026-12-03, decisão do Maestro após F0-09)
**Contexto.** F0-09: 43 snapshots mensais contínuos (2023-05 a 2026-11), 294 GB, 30/7/7 colunas em Estabelecimentos/Empresas/Simples no primeiro e no último mês (meses intermediários não comparados). Sem garantia de retenção: a Receita pode apagar ou regravar pastas antigas.
**Decisão.**
1. **Recorte de São Carlos, todos os 43 meses, assim que F1-06 + importador existirem**: streaming arquivo a arquivo, filtro `MUNICIPIO=7079`, nada inteiro no disco. Cada mês vira um `snapshot` (ADR-009) com `layout_versao` conferido pelo cabeçalho/contagem de colunas; divergência de layout = parar aquele mês e reportar.
2. **Manifesto nacional de todos os meses**: durante o streaming, gravar URL, tamanho, sha256 e `Last-Modified` de cada arquivo — prova do que existia, mesmo que a Receita mude depois.
3. **Originais nacionais no COLD** (5 TB comportam): job de arquivamento em segundo plano, com teto de banda configurável e só depois de o COLD ter passado no teste real com rclone. Valor: expansão futura para outras cidades com histórico. Prioridade abaixo do recorte de São Carlos.
4. Sem Sócios (ADR-008). `cnpj.tar.gz` (64 GB, a partir de 2025-05) não verificado: não usar até conferir.
**Revisão (2026-12-03, pedido do operador):** `rpd=600`, subindo +100 a cada 24 h sem 429/403/503, até 720 (= `rph` 30 × 24, acima disso sem efeito). Mantidos: 1 por vez, intervalo de 60 s, `rph=30`. Ao primeiro 429/403/503: volta a `rpd=120`, registro aqui e aviso ao Maestro.
**Limites da fonte `receita_cnpj` (decisão do Maestro):** 1 requisição por vez, intervalo mínimo 60 s, `rph=30`, `rpd=120` (~30 min de espera por mês; backfill de 43 meses em ~9 dias). São arquivos publicados justamente para download em lote; o gargalo real é a banda. Qualquer 429/503 ou queda de desempenho do servidor → backoff/suspensão do `fetch` (ADR-005) e revisão destes números.
**Consequência.** Tráfego estimado ~267 GB para o recorte (extrapolado, F0-09) + upload equivalente para os originais. Ritmo controlado pelos limites da fonte `receita_cnpj` (ADR-005).

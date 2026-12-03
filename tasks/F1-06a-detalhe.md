# F1-06a — contrato do núcleo temporal, **versão 2 (Rev. 3)** (Gerente Claude)
Substitui a versão anterior. Fonte: `tasks/F1-06-schema-v1.md`, ADR-009 inteira (**Rev. 3 prevalece**), ADR-002, ADR-004, ADR-008. Aproveite o que já escreveu e for compatível. Discordou ou achou contradição: **reporte, não improvise**.

## Quem escreve o quê
- **T1 (implementação):** `db/migrations/0100_*`–`0199_*`, `config/resolution.toml`, `config/freshness.toml`, `ics/temporal.py`, `scripts/admin/`.
- **T2 (testes):** só `tests/test_schema_temporal.py`, a partir deste contrato e da ADR, **sem ler o SQL/código do T1** antes de terminar de escrever.
Não editem arquivo do outro, nem `scripts/infra/`, nem `db/migrations/0000_*`. Sem commit. Nada em `C:\ics\data` ou `C:\ics\secrets`.

## Migrações
SQL puro; sem `BEGIN/COMMIT`, `CREATE ROLE/DATABASE/EXTENSION`, `OWNER TO`, barra invertida fora de literal, caminho local (o validador é `scripts/infra/migrate.ps1`). **PostGIS já existe** (criado pela infra). Roda como `<amb>_owner`; role app = `regexp_replace(current_user,'_owner$','_app')`, erro se não terminar em `_owner` ou não existir; grants por `format('%I')` em bloco `DO`.

## Tabelas
- `ingestion_run(id identity, fonte, url, coletado_em, metodo, sha256_origem, bytes, versao_codigo, versao_schema, estado in ('em_andamento','concluida','falhou'), erro, publicado_em timestamptz)`. `publicado_em` é imposto por trigger (`clock_timestamp()`) na passagem para `concluida`; nunca aceito do cliente. Lote publicado não muda mais. **Inserir observation/verification/snapshot/establishment_seen em lote publicado ou falho = erro.**
- `entity(id identity, tipo in ('pessoa_juridica','estabelecimento_cadastral','unidade_fisica','marca','grupo_empresarial'), chave_natural, criado_em)`; único `(tipo, chave_natural)`; `^[0-9A-Z]{8}$` obrigatório em pessoa_juridica, `^[0-9A-Z]{12}[0-9]{2}$` em estabelecimento_cadastral; `unidade_fisica` exige nulo.
- `observation(id identity, entity_id, atributo, valor jsonb, valor_geom geometry(Point,4326), valor_entity_id fk entity, ausencia in ('desconhecido','nao_informado','nao_aplicavel','removido','inexistente'), origem_observation_id fk /* geo -> endereço */, fonte, referencia date not null, valido_desde_min date, valido_desde_max date not null, data_efetiva_conhecida bool not null, registrado_em /* informativo, trigger */, ingestion_run_id fk not null, evidence_sha256, evidence_ref, estado (7 estados), precisao smallint, protocolo_versao, extrator_versao, corrige_id fk)`.
  - `num_nonnulls(valor, valor_geom, valor_entity_id, ausencia) = 1`; `valor` nunca é JSON null. Sem coluna de confiança numérica (R11).
  - Atributos validados: `endereco` = objeto com as chaves `logradouro, numero, bairro, cep, municipio, uf`; `cnaes_secundarios` e `marcas` = array **ordenado e sem repetição** (a função canonicaliza); `geo` só em `valor_geom`; `rel_*` só em `valor_entity_id`.
  - Único `(ingestion_run_id, entity_id, atributo, fonte)` (idempotência). `corrige_id` só mesma entidade e atributo.
- `verification(id, observation_id, verificado_em date, registrado_em, fonte, protocolo_versao, resultado in ('confirmado','divergente','nao_localizado','falha'), evidence_ref, ingestion_run_id)`; único `(observation_id, verificado_em, fonte, protocolo_versao, resultado)`.
- `snapshot(id, fonte, referencia date, layout_versao, manifesto_sha256, obtido_em, cobertura in ('completa','parcial','lacuna'), ingestion_run_id not null)`; único `(fonte, referencia)` onde `cobertura <> 'lacuna'`.
- `establishment_seen(entity_id, snapshot_id, pk)`; só estabelecimento_cadastral; recusa lacuna; visibilidade e imutabilidade seguem o lote do snapshot.
- `resolution_config(versao text pk, regras jsonb, freshness jsonb, carregado_em /* clock_timestamp, trigger */)`.
- `consolidated_attribute(entity_id, atributo, valor, observation_id_escolhida, regra_versao, motivo, conflito, calculado_em, pk(entity_id, atributo))` — só cache do estado atual.
- `admin_authorization(id, categoria in ('privacidade','seguranca','retencao','restauracao','migracao'), motivo not null não vazio, autorizado_por não vazio, escopo /* nome da tabela */, expira_em, criado_em)`.
- `admin_audit(id, quem, quando, authorization_id, motivo, autorizado_por, tabela, ids, acao, antes jsonb, antes_sha256)`.

## Funções
`publicar_lote(p_run bigint)`.

`registrar_observacao(p_entity, p_atributo, p_valor jsonb, p_fonte, p_referencia, p_run, p_protocolo, p_extrator, p_data_efetiva date default null, p_estado text default 'confirmado', p_precisao smallint default null, p_evidence_sha256 text default null, p_evidence_ref text default null, p_corrige_id bigint default null, p_valor_geom geometry default null, p_valor_entity_id bigint default null, p_ausencia text default null, p_origem_observation_id bigint default null) returns table(observation_id bigint, verification_id bigint)`
- Enxerga lotes publicados **mais o próprio `p_run`**. "Vigente" = mesma (entidade, atributo, fonte), não corrigida, `valido_desde_max <= p_referencia`, maior max, depois id.
- **Nova observação** se mudar valor (qualquer das 4 formas), data efetiva (informada e diferente), estado ou precisão, ou se houver `p_corrige_id`. Senão: fontes em `verificacao.por_presenca` da config vigente (`receita_cnpj`) **não gravam nada** (a presença verifica); as demais gravam verificação `confirmado` em `p_referencia` (nada, se `p_referencia` = referência da vigente). Retorno: só o id do que foi criado.
- Com data efetiva: `min = max = data_efetiva`, `data_efetiva_conhecida`. Sem: `max = p_referencia`, `min` = última confirmação da vigente **estritamente anterior** a `p_referencia` (nulo se não há vigente). Correção sem data efetiva copia a janela da corrigida.
- Repetir a mesma chamada no mesmo lote não duplica nem falha; conteúdo diferente com a mesma chave = erro. `pg_advisory_xact_lock` por (entidade, atributo, fonte).
- Premissa: importador processa snapshots em ordem crescente.
- **Confirmações** de uma observação: sua `referencia`; verificações `confirmado`; e, para fonte `por_presenca`, referências de snapshots em que a entidade foi vista enquanto a observação era a vigente da fonte.

`estado_em(p_data date, p_conhecido_ate timestamptz default now(), p_regra_versao text default null)` returns table `(entity_id, atributo, valor jsonb, ausencia, observation_id, fonte, estado, incerto, candidatos jsonb, conflito, motivo, valido_desde_min, valido_desde_max, ultima_confirmacao date, regra_versao)`, uma linha por (entidade, atributo). `valor`: geo como GeoJSON, relação como `{"entity_id": n}`.
Ordem obrigatória:
1. **Recorte:** só linhas de lotes com `publicado_em <= p_conhecido_ate` (observações, verificações, snapshots, presenças). `registrado_em` não é critério.
2. **Correções** do recorte substituem a alvo.
3. **Validade** por fonte: certa = maior `valido_desde_max <= p_data`. Se há observação posterior com `min < p_data < max` → **incerto**: `valor`, `observation_id`, `ausencia` **nulos**, `candidatos` = array com os dois `{valor, ausencia, observation_id, fonte}` (antigo e novo). Observação com `min` nulo não vale antes do próprio `max`. Em `p_data = max` o novo é certo.
4. **Resolução** entre fontes: precedência fixa por atributo (`autoridade.<atributo>`, senão `autoridade.default`; não listadas por último, em ordem de nome). Estado `nao_localizado`/`nao_verificado` fica atrás de qualquer outro. Sem pesos nem desempates. `conflito` = valores distintos entre os candidatos que não sejam esses dois estados. `motivo`: `fonte_unica`, `precedencia`, `estado` ou `ordem_estavel`. Se a fonte vencedora está incerta, a linha sai incerta.
5. **Atualidade:** `p_conhecido_ate::date - ultima_confirmacao > prazo_dias` → `estado='desatualizado'`. Nunca usar `now()` na conta.
Regra: `p_regra_versao`, senão a de maior `carregado_em <= p_conhecido_ate`; não havendo, erro.

`estado_retrospectivo(p_data)` = `estado_em(p_data, now())`. `estado_contemporaneo(p_data, p_conhecido_ate)` (sem default) = `estado_em`. `consolidar()` recria o cache a partir do retrospectivo de `current_date`. Resolução implementada **uma vez só**.

`presenca(p_entity, p_fonte, p_conhecido_ate default now())` → `(referencia, status)`: `presente`, `ausente` (cobertura completa), `desconhecido` (parcial), `lacuna`. Snapshot real prevalece sobre lacuna do mesmo mês. Ausência não cria observação.

## Imutabilidade
`entity, observation, verification, snapshot, establishment_seen, resolution_config`: app só `SELECT, INSERT`; `admin_audit`: app só `SELECT`; `admin_authorization`: app nada. `ingestion_run`: app `SELECT, INSERT, UPDATE(estado, erro, bytes, sha256_origem)`. `consolidated_attribute`: app DML (sem TRUNCATE). App nunca tem TRUNCATE.
Trigger bloqueia UPDATE, DELETE, TRUNCATE nas imutáveis **inclusive para owner**. Override: usuário corrente é dono da tabela **e** `ics.admin_authorization_id` aponta para autorização existente, não expirada, com `escopo` = tabela (a variável sozinha não autoriza nada). Grava `admin_audit`. Categoria `privacidade`: `antes` **nulo**, só `antes_sha256`. TRUNCATE não tem override. `admin_audit` e `admin_authorization` nunca mudam. Lote publicado também só muda por override.

## Python
- `ics/temporal.py`: `load_config(conn, resolution_path=..., freshness_path=...) -> versao` (sha256 do conteúdo canônico; idempotente); `pertence_ao_recorte(municipio_codigo, cnpj, cnpjs_conhecidos) -> bool` = município `7079` **ou** CNPJ já conhecido (R8).
- `resolution.toml`: `[autoridade] default = [...]` (ids de `config/sources.toml`), `[verificacao] por_presenca = ["receita_cnpj"]`. `freshness.toml`: `[prazo_dias] default = ...` (provisórios, diga no comentário).
- `scripts/admin/override.py`: `main(argv)`; `--env-file --motivo --autorizado-por --categoria --tabela observation --ids 1,2 --acao apagar|redigir`. Motivo/autorizador vazios → erro antes de conectar. Cria a `admin_authorization` (escopo, expira em 15 min), age na mesma transação; `redigir`: zera valor/geom/relação e `evidence_ref`, `ausencia='removido'`; id inexistente → nada muda. Depois exporta as linhas novas de `admin_audit` (JSONL) por `StorageManager.put(group="auditoria", reproducible=False)` (parâmetro injetável nos testes; chega ao COLD só quando ele for ligado). Nunca imprime senha.

## Testes (T2)
Cluster **descartável**: `initdb` em `tmp_path_factory` com `C:\ics\pgsql\bin` (`ICS_PG_BIN` sobrescreve), só `127.0.0.1`, porta livre, derrubado no fim; roles `dev_owner` (NOSUPERUSER) e `dev_app`; superusuário cria `postgis` no template; migrações em ordem com `psql -v ON_ERROR_STOP=1 -1` como `dev_owner`; banco novo por teste. Sem binários → skip com motivo. Dados sintéticos. Escritas e leituras como app, salvo admin.

`test_01_...` a `test_20_...`, na numeração da tarefa e da Rev. 3. **Cada um precisa falhar se a regra quebrar**: afirme valores, contagens e o caso negativo. Mínimos: 1 reconstrói mês 1 · 2 uma observação + N verificações (fonte comum) e, para `receita_cnpj`, zero verificações com atualidade vinda da presença; repetição não duplica · 3 antes/depois da publicação · 4 ambas preservadas, precedência vence mesmo sendo mais antiga, `motivo`, `conflito`, `nao_localizado` não derruba valor · 5 `ausente`, sem observação · 6 volta · 7 correção; original preservada; `corrige_id` de outra entidade recusado · 8 janela correta, não a data do snapshot como efetiva · 9 `min=max`, sem incerteza na véspera · 10 `lacuna`, nada inventado, janela atravessa · 11 nada publicado depois de `conhecido_ate` altera **nenhuma coluna** (compare a saída inteira, inclusive versão de regra nova) · 12 app UPDATE/DELETE falham; trigger barra mesmo com grant temporário e variável; owner sem autorização falha; expirada/escopo errado falha; válida grava audit; `admin_audit` inalterável; `override.py` · 13 dois candidatos, `valor` nulo; nas bordas certo · 14 correção posterior invisível no contemporâneo · 15 `desatualizado` muda com `conhecido_ate`, não com o relógio · 16 lote não publicado invisível; `conhecido_ate` entre início e publicação continua sem ver depois; inserir em lote publicado falha; cliente não forja `publicado_em` · 17 `pertence_ao_recorte` e mudança de município como observação, `presente` · 18 CNAEs em outra ordem não criam observação; conjunto diferente cria · 19 TRUNCATE falha (app e owner) · 20 privacidade: audit sem o conteúdo (procure a string no audit inteiro e no export), com hash.

## Entrega
Ao "Gerente Claude": resumo, saída do pytest, dúvidas/contradições, tempo e tokens (ou "indisponivel").

# F1-07 — contrato (complementa tasks/F1-07-importador-cnpj.md)
**Donos.** T1: `ics/importers/__init__.py`, `ics/importers/cnpj.py`, e em `config/sources.toml` apenas `enabled = true` de `receita_cnpj` (não mude limites). T2: só `tests/test_importer_cnpj.py`, escrito a partir deste contrato, **sem ler o código do T1**. Sem commit, sem rede nos testes, sem dependência nova. Ninguém executa o importador contra a Receita (o gerente executa).
Layout: `docs/research/cnpj-layout.md`. API temporal: migrações 0100–0102.

## Interface
- `main(argv=None, *, fetcher=None, storage=None, conn=None, workdir=None, sleep=time.sleep) -> dict` (relatório). `fetcher` tem `fetch(source_id, url, method=)` e `fetch_stream(source_id, url)` como `ics.fetch.Fetcher`. `conn` = conexão psycopg da role app, em autocommit.
- CLI: `--env dev|lab|ops`, `--mes AAAA-MM` ou `--desde X --ate Y` (ordem crescente). Sem `conn`: lê `.env.<env>.app` em `ICS_SECRETS_DIR` (padrão `C:\ics\secrets`); nunca `_owner`. Define `ICS_STORAGE_ROOT` padrão `C:\ics\evidence\<env>` antes de criar storage. `workdir` padrão `C:\ics\state\import\<env>`.
- Base: `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/<AAAA-MM>/`.

## Fluxo de um mês
1. `fetch(..., method="PROPFIND")`, status 207; XML → nome, tamanho, Last-Modified. Faltando algum dos 10 Estabelecimentos, 10 Empresas ou Simples.zip → erro.
2. Cada zip por `fetch_stream`, descompactado em memória limitada (stdlib: cabeçalho local + `zlib` raw deflate; método store também). Conferir CRC-32 (cabeçalho ou data descriptor), um único membro, e **consumir o stream até o fim** (só então há `sha256`). Zip truncado/CRC errado → erro, nada daquele arquivo é aproveitado.
3. CSV: latin-1, `;`, aspas, sem cabeçalho; remover `\x00`. Qualquer linha com nº de colunas ≠ 30 (Estab.) / 7 (Empresas) / 7 (Simples) → parar o mês, nada publicado.
4. Estabelecimentos: manter se `pertence_ao_recorte(municipio, cnpj14, conhecidos)` (`conhecidos` = entidades estabelecimento do banco). Empresas e Simples: só CNPJ básicos dos mantidos. CNPJ é texto (alfanumérico).
5. **Minimização antes de qualquer escrita em disco:** nos mantidos, zerar colunas 22–28 (telefones, fax, e-mail) de Estabelecimentos e coluna 4 (qualificação do responsável) de Empresas; na razão social de natureza `2135` ou `4xxx`, remover sequências de 11 dígitos (CPF).
6. Retomada: por arquivo, gravar em `workdir/<AAAA-MM>/` o filtrado (`.csv.gz`) e um `.json` (url, bytes, sha256, last_modified, linhas lidas/mantidas, data do membro), de forma atômica; arquivo já concluído não é baixado de novo. Se o conjunto `conhecidos` ou a listagem (tamanho/Last-Modified) mudou, refazer.
7. `FetchDeferred` → `sleep` até `ready_at` e repetir (sem teto). `FetchRestartRequired` → refazer o arquivo do zero, no máximo 2 vezes. `SourceSuspended` e demais → propagar.
8. `referencia` = data de extração no nome do membro (`...D61114...` = 2026-11-14), a maior entre os arquivos; se o mês dessa data ≠ mês pedido → erro. (Nunca usar o dia 1º.)
9. Mês já publicado → não faz nada, sai 0 com `ja_publicado`. Mês anterior a um já publicado → recusa (ADR-009 R2).
10. Banco: `load_config`; um `ingestion_run` por mês, commitado antes; run `em_andamento` antigo do mesmo mês vira `falhou`. Observações **em lotes de transação** (≈200 estabelecimentos): `registrar_observacao` pega advisory lock por chamada e uma transação única estoura a tabela de locks. Em erro, run = `falhou`. Ao final: `snapshot` (cobertura `completa`, `layout_versao='receita-30-7-7'`, `manifesto_sha256`) + `establishment_seen` de todos os mantidos; depois `publicar_lote` em transação própria.
11. Storage: um `put` por arquivo filtrado (gzip com `mtime=0`), `group="receita/sao-carlos/AAAA-MM"`, `reproducible=True`; manifesto nacional JSON (todos os arquivos da listagem: url, tamanho, Last-Modified, sha256 quando baixado) em `group="receita/manifesto/AAAA-MM"`, `reproducible=False`.

## Atributos (fonte `receita_cnpj`)
Vazio → `ausencia='nao_informado'`. Códigos como texto, como vêm. Datas `AAAAMMDD`; `0`/`00000000`/inválida/antes de 1800 = não informada.
- `estabelecimento_cadastral`: `matriz_filial`, `nome_fantasia`, `situacao_cadastral` (data efetiva = col. 7), `motivo_situacao`, `data_inicio_atividade` (ISO), `cnae_principal`, `cnaes_secundarios` (array ordenado, sem repetição; vazio = `[]`), `endereco` (objeto: `tipo_logradouro, logradouro, numero, complemento, bairro, cep, municipio, uf`), `rel_pessoa_juridica` (`valor_entity_id`).
- `pessoa_juridica`: `razao_social`, `natureza_juridica`, `porte`, `pessoa_natural_relacionada` (bool: natureza `2135` ou `4xxx`), `opcao_simples`, `opcao_mei` (bool S/N; data efetiva = data de opção se S, de exclusão se N). Básico ausente do Simples → os dois com `ausencia='nao_informado'`. Básico ausente de Empresas → não gravar os atributos de Empresas e contar em `empresas_ausentes`.
- Não gravar mais nada (sem sócios, contato, capital social).

## Relatório (dict, impresso em JSON e salvo em `workdir/<AAAA-MM>/relatorio.json`)
`mes, referencia, run_id, status, arquivos[{nome, linhas_lidas, linhas_mantidas, bytes, sha256}], estabelecimentos_sao_carlos, ativos (situação 02), baixados (08), outras_situacoes, fora_do_territorio, empresas_ausentes, observacoes_novas, segundos, bytes_trafegados, pico_ram_bytes (Windows: PeakWorkingSetSize via ctypes), hot_bytes`.

## Testes mínimos (T2) — zips sintéticos, dados inventados, Postgres descartável (reaproveite a fixture de `tests/test_schema_temporal.py`)
Cada um precisa falhar se a regra quebrar:
1 filtro por município e básicos nos 3 tipos · 2 telefone/e-mail/qualificação/CPF não aparecem em **nenhum** lugar (banco, storage, workdir, relatório) · 3 atributos e valores esperados via `estado_em` · 4 reimportar o mês não cria nada · 5 mês 2 sem mudança: zero observações novas, presença registrada · 6 mês 2 com mudança de endereço para outro município: observação nova, continua presente (R8) · 7 CNPJ some no mês 2: `presenca` = ausente, sem observação inventada · 8 colunas erradas → nada publicado, run `falhou`, e nova tentativa corrigida funciona · 9 zip truncado e CRC errado → erro · 10 `FetchDeferred` dorme e continua; `FetchRestartRequired` refaz; após falha no 15º arquivo, nova execução não baixa de novo os concluídos · 11 mês anterior ao publicado é recusado · 12 `referencia` vem do nome do membro; mês divergente → erro · 13 data efetiva da situação cadastral e Simples ausente · 14 manifesto contém todos os arquivos da listagem, com sha256 correto dos baixados · 15 volume que estoura locks se for transação única (≥ 2.000 estabelecimentos) importa.

## Desempenho (T1 mede e reporta)
Mês sintético com 60.000 estabelecimentos de São Carlos: tempo da carga no banco (1º mês e 2º mês sem mudanças), e velocidade de filtragem (linhas/s). Cluster descartável; derrube ao terminar.

# F1-10 — contrato (complementa tasks/F1-10-mapear-territorio.md)
**Donos.** Bucha Antigravity 4: `docs/research/malhas-ibge.md`, `db/migrations/0104_territorio.sql`, `ics/geo/territorio.py`, `docs/mapa/index.html`. T2: só `tests/test_territorio.py` (a partir deste contrato, sem ler o código).
**Não tocar:** `config/*.toml` (o Gerente Codex está editando; o bloco `[sources.ibge_geo]`, `enabled = false`, vai **dentro do relatório de pesquisa** e o gerente o insere depois), `ics/geo/cnefe.py`, `ics/geo/__init__.py`, `ics/importers/`, `ics/storage.py`, `ics/fetch.py`, `ics/temporal.py`, outras migrações. Sem dependência nova, sem commit. Buchas Antigravity: sem banco real, sem ler `C:\ics\data|evidence|state` (regra 14). Binários do Postgres só para cluster temporário de teste.

## Migração 0104 (aditiva, `SET LOCAL lock_timeout = '1s'`, permissões no padrão de 0202)
- `territorio_setor(fonte_sha256 text, cd_setor text, cd_bairro text NULL, geom geometry(MultiPolygon,4326) NOT NULL, PRIMARY KEY (fonte_sha256, cd_setor))`
- `territorio_bairro(fonte_sha256 text, cd_bairro text, nome text NOT NULL, nome_normalizado text NOT NULL, geom geometry(MultiPolygon,4326) NOT NULL, PRIMARY KEY (fonte_sha256, cd_bairro))`
- Índices GiST na geometria. SRID 4326, o mesmo do atributo `geo` (malha do IBGE em SIRGAS 2000/4674 → `ST_Transform` na carga).

## `ics/geo/territorio.py`
- `normalize_bairro(texto) -> str`: sem acento, maiúsculas, espaços simples, prefixos comuns expandidos (JD/JARD→JARDIM, VL→VILA, PQ/PRQ→PARQUE, RES→RESIDENCIAL, CJ/CONJ→CONJUNTO); None → "".
- `carregar(conn, sha256, setores, bairros)`: `setores` = [{cd_setor, cd_bairro|None, wkt}], `bairros` = [{cd_bairro, nome, wkt}], WKT já em 4326; idempotente.
- `atribuir(conn, sha256, itens) -> list`: item `{entity_id, lon|None, lat|None, bairro_cnpj|None}` → `{entity_id, nivel, cd_setor, cd_bairro, bairro, borda}`.
  1. ponto coberto por setor (`ST_Covers`, borda conta; em mais de um → menor `cd_setor`, `borda=true`) → `ponto_setor`; bairro = `cd_bairro` do setor, senão polígono de bairro que cobre o ponto, senão None.
  2. sem ponto ou ponto fora de todos os setores → casa `normalize_bairro(bairro_cnpj)` com `nome_normalizado` (só se houver exatamente um) → `nome_bairro` (cd_setor None).
  3. senão `nao_localizado` (todos os campos None). Nunca "o mais próximo".
- `run(conn, sha256, data=None) -> relatorio`: estabelecimentos ativos ("02") de São Carlos via **uma** leitura de `estado_em`; ponto = atributo `geo`, fonte `geocode_cnefe` (decisão do Maestro; em `estado_em` o `valor` vem em GeoJSON; nível do casamento no atributo `geo_casamento`, JSON; não localizado = ausência); grava atributo `territorio` com `registrar_observacao`: fonte `territorio_v1`, valor `{"nivel","cd_setor","cd_bairro","bairro"}`; `nao_localizado` → valor NULL, `p_ausencia='nao_informado'`, `p_estado='nao_localizado'`; `ponto_setor` herda o estado da localização; `nome_bairro` → `provavel`. Um `ingestion_run`, lotes de 250 por transação, idempotente. Relatório: contagem por nível e por bairro.
- `exportar(conn, sha256, destino, data=None)`: `bairro_segmento.csv` (bairro, segmento, quantidade; segmento = observação `segmento` da F1-09, ausente → `nao_classificado`); `bairros.geojson` (só polígonos de bairro com `nome`, `total`, `por_segmento`; **nenhum ponto, CNPJ ou nome de empresa**); `dados.js` (`window.DADOS = <mesmo geojson>;`).
- `python -m ics.geo.territorio --env dev`: download oficial por `ics.fetch.fetch_stream("ibge_geo", url)` para arquivo temporário, recorte só do município 3548906 (sem biblioteca nova; se o formato oficial permitir, GeoPackage via `sqlite3`), recorte guardado pelo `StorageManager` (grupo `ibge/malhas/2022/3548906`), temporário apagado. Conexão por `ics.importers.cnpj.app_connection`.
- `docs/mapa/index.html`: estático, offline, sem CDN e sem tiles; lê `dados.js` por `<script>`; desenha polígonos em SVG coloridos pela contagem, com legenda; nomes inseridos como texto (`textContent`), nunca HTML.
- **Região comercial:** só a proposta de regra, no relatório de pesquisa.

## Emenda 1 (Maestro, 2026-12-03): São Carlos não tem bairros oficiais na malha 2022
- Substitui `bairros.geojson`: `exportar` gera `setores.geojson` e `dados.js` com **polígonos de setor censitário** de São Carlos e propriedades `{cd_setor, total, por_segmento, bairro_declarado, bairro_rotulo, bairro_estado}`.
- `bairro_declarado` = o mais frequente de `normalize_bairro(endereco.bairro)` entre os estabelecimentos ativos atribuídos ao setor por ponto (empate → ordem alfabética; nenhum → null). `bairro_rotulo = "declarado no CNPJ"`, `bairro_estado = "provavel"`. A página mostra o rótulo junto do nome.
- `bairro_segmento.csv`: colunas `bairro, origem, segmento, quantidade`; bairro = o declarado no CNPJ do próprio estabelecimento, normalizado; `origem = "declarado no CNPJ"`; sem bairro → `nao_informado`.
- Estabelecimento sem ponto: entra só no CSV pelo bairro declarado (sem polígono). `atribuir` não muda (com bairros oficiais ausentes, quem não tem ponto sai `nao_localizado` de polígono).
- `docs/research/malhas-ibge.md`: acrescentar a pendência "verificar se a Prefeitura de São Carlos publica malha oficial de bairros como dado aberto" (só localizar e registrar a licença; sem coletar).

## Testes mínimos (T2; polígonos sintéticos, cluster temporário, sem rede)
normalização · ponto dentro · fora → cai no nome · na borda de dois setores · sem ponto · nome sem casamento e nome ambíguo → `nao_localizado` · carga idempotente · `run` grava e não duplica · exportação não contém ponto/CNPJ. `--basetemp` próprio.

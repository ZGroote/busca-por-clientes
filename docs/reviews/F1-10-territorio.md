# F1-10 — Revisão (1ª rodada)
Gerente Claude, 2026-12-03. Executor: Bucha Antigravity 4 (~7 min, tokens indisponíveis). Testes do T2 ainda não escritos.

## Testado por mim
- Os dois endereços do relatório e do código dão **404** (`HEAD`). Os corretos, pela listagem oficial: `censo_2022/setores/gpkg/UF/SP/SP_setores_CD2022.gpkg` (170M) e `censo_2022/bairros/gpkg/UF/SP/SP_bairros_CD2022.gpkg` (8,5M).
- Baixei o arquivo de bairros (8.884.224 bytes, pasta temporária): 2.235 polígonos, 58 municípios, SRC 4674, coluna `CD_MUN` presente; **São Carlos (3548906): 0**. A explicação do relatório sobre o critério do IBGE não tem link.

## Veredito: devolvida
1. URLs erradas no código e na pesquisa; marcar o que foi testado (0 bairros) e dar link ou retirar a explicação sem fonte.
2. `run`: erro no meio deixa o `ingestion_run` em `em_andamento`; precisa virar `falhou`.
3. `sqlite3` aberto com `with` não fecha a conexão; fechar antes de apagar o temporário e montar o URI com `Path.as_uri()`.
4. `index.html`: projeção sem `cos(latitude)` deforma o mapa.
5. Falta teste do leitor GeoPackage (cabeçalho GP): pedido ao T2.

## Depende do Maestro
Sem bairros oficiais, `bairros.geojson` fica vazio e `nome_bairro` nunca casa. Proposta: polígonos por **setor censitário** com contagens; nome de bairro = o mais frequente do campo `bairro` do CNPJ normalizado no setor, rotulado "declarado no CNPJ" (`provável`); sem ponto → bairro declarado, sem polígono.

## Correções posteriores e execução real em DEV (2026-12-03)

### Defeitos achados só na execução real (os testes não pegavam), corrigidos pelo Antigravity 4
1. Catálogo de evidências conectava sem senha (`conn.info.dsn`); teste novo cobre.
2. Consultas juntavam o resultado de `estado_em` consigo mesmo: custo quadrático, >17 min sem terminar (consulta minha cancelada). Agora uma chamada e uma agregação. Sem teste de desempenho.

Testes: 27 passed. Quebra proposital (antes dessas duas correções): 11/11 mutações reais pegas; a 12ª era equivalente.

### Resultado (run 13; ativos de São Carlos no mês 2023-07)
| | |
|---|---|
| Ativos | 42.116 |
| Atribuídos a setor por ponto | 40.129 (95,3%) |
| Não localizados | 1.987 (4,7%) |
| Setores | 476, dos quais 439 com estabelecimentos (todos com bairro declarado; máximo 1.375 num setor) |
| Sem segmento (`nao_classificado`) | 595 (classificação anterior à publicação de 2023-07) |

Exportação em `C:\ics\state\territorio\dev\mapa\` (fora do repo): sem pontos e sem sequência de 14 dígitos. `index.html` copiado junto; **o mapa não foi aberto em navegador por mim**.

### Ressalvas
1. Bairro "declarado no CNPJ" é texto livre: **834 nomes distintos**, 525 com 1 ou 2 estabelecimentos (grafias e variantes). Precisa de normalização antes de virar análise por bairro.
2. Cada execução baixa de novo as duas malhas (~180 MB) e a fonte permite 6 pedidos/hora; guardar o recorte e reaproveitar.
3. A leitura de estado levou ~20 min com 3 meses publicados (ver consolidado: `estado_em` não escala).
4. `tests/test_fetch.py` falha até incluir `ibge_geo` nas fontes esperadas (arquivo em edição pelo Gerente Codex).

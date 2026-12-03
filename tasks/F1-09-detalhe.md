# F1-09 — contrato (complementa tasks/F1-09-filtrar-classificar.md)
**Donos.** Bucha Antigravity 3: só `config/segmentos.toml`. T1: só `ics/classify.py`. T2: só `tests/test_classify.py` (a partir deste contrato, sem ler o código do T1; usa regras sintéticas próprias, e um teste valida o `config/segmentos.toml` real quando ele existir).
**Não tocar** (o backfill B4 está rodando e cada bloco novo reimporta o código): `ics/importers/cnpj.py`, `ics/storage.py`, `ics/fetch.py`, `ics/temporal.py`, `config/*.toml` existentes, `db/migrations/`. Sem commit, sem rede nos testes, sem banco real, sem dependência nova.

## A. `config/segmentos.toml`
```toml
versao = "1"
[segmentos]   # os nove do §8 + comuns + outros
restaurantes = { nome = "Restaurantes", relevancia = "alta", operacao = "presencial" }   # relevancia: alta|media|baixa|nao_aplicavel ; operacao: presencial|digital|indefinida
outros = { nome = "Outros", relevancia = "baixa", operacao = "indefinida" }
[cnae]        # subclasse CNAE 2.3, 7 dígitos, sem pontuação
"5611201" = { segmento = "restaurantes", descricao = "<oficial>", fonte = "<url IBGE/CONCLA>", acesso = "2026-12-03" }
# opcional: por_nome = { barbearias = ["BARBEAR", "BARBER"] }   -> se o nome fantasia contiver o termo (sem acento, maiúsculas)
# opcional: desempate = ["restaurantes", "padarias"]            -> o 1º CNAE secundário (em ordem de código) mapeado para um destes vence
[natureza]    # código de natureza jurídica (4 dígitos) ou prefixo terminado em "*"
nao_aplicavel = ["1*", "3*"]   # cada entrada comentada com descrição e fonte
[tipo_operacao]
cnaes_digitais = []     # subclasses cuja atividade é essencialmente on-line
cnaes_sem_ponto = []    # holdings, participações etc.: sem estabelecimento aberto ao público
termos_residenciais = ["APTO", "APARTAMENTO", "CASA", "FUNDOS", "BLOCO"]   # no complemento
[duvidas]     # "<cnae ou tema>" = "<ambiguidade e proposta>"
```
CNAE não listado → `outros`. Descrições vêm da tabela oficial do IBGE; **não inventar** código nem descrição.

## B. `ics/classify.py`
- `load_rules(path) -> dict`: valida (segmento citado existe; relevancia/operacao no conjunto; CNAE 7 dígitos; `outros` existe) → `ValueError`. Acrescenta `regra` = `"<versao>-<12 primeiros hex do sha256 do arquivo>"` e `sha256`.
- `classify(registro, regras) -> {"segmento", "relevancia_comercial", "tipo_operacao", "motivos": {as três}}` — função pura. `registro`: `cnae_principal`, `cnaes_secundarios` (lista), `situacao_cadastral` ("02" = ativa), `natureza_juridica`, `endereco` (dict com `logradouro`, `complemento`, … ou None), `nome_fantasia`, `opcao_mei` (bool/None). Chaves ausentes ou None são aceitas.
- **segmento:** CNAE principal; `por_nome` (nome fantasia) e depois `desempate` (secundários) só se a entrada os declarar; sem CNAE → `outros`.
- **relevancia_comercial**, primeira regra que casar: situação ≠ "02" → `nao_aplicavel`; natureza em `natureza.nao_aplicavel` → `nao_aplicavel`; segmento com `nao_aplicavel` → `nao_aplicavel`; senão a do segmento, com: sem logradouro → `baixa`; MEI **e** complemento residencial → um nível abaixo (alta→media, media→baixa).
- **tipo_operacao**, primeira regra: situação ≠ "02" ou sem CNAE → `nao_verificado`; CNAE em `cnaes_digitais` ou segmento `digital` → `digital_provavel`; sem logradouro, CNAE em `cnaes_sem_ponto`, ou MEI com complemento residencial → `sem_operacao_verificavel`; segmento `presencial` → `fisico_provavel`; senão `nao_verificado`. **Nunca** `confirmado`.
- Termo residencial casa por palavra inteira no complemento sem acento, em maiúsculas.
- `run(conn, regras, data=None) -> relatorio`: uma única leitura de `estado_em(data ou current_date, clock_timestamp())` (custa minutos: não repetir; pivotar em SQL), só `estabelecimento_cadastral` com `endereco.municipio = '7079'`; natureza e `opcao_mei`: do estabelecimento se houver, senão da pessoa jurídica (`rel_pessoa_juridica` → valor `entity_id`).
  Grava os atributos `segmento`, `relevancia_comercial`, `tipo_operacao` (valor = string JSON) com `registrar_observacao`: fonte `classificador_v1`, referência = a data usada, protocolo = `regras["regra"]`, extrator `classify-v1`, `p_estado` `provavel` (ou `nao_verificado` quando o valor for `nao_verificado`), `p_evidence_sha256` = sha das regras, `p_evidence_ref` = o motivo.
  Um `ingestion_run` (fonte `classificador_v1`), gravação **em lotes de 250 por transação** (lock consultivo por fato: transação única estoura a tabela de locks), `concluida` só no fim; erro → `falhou`. Rodar de novo sem mudança não cria observação; regra nova que muda o valor cria observação nova sem apagar a anterior.
- Relatório: `run_id`, `regra`, `estabelecimentos`, `contagem` (segmento|relevancia|tipo → n), `amostra` (até 20 por segmento, semente fixa 109, CNPJ mascarado `**.***.NNN/NNNN-**`, mantendo só o meio), `segundos`.
- CLI: `python -m ics.classify --env dev [--data AAAA-MM-DD] [--relatorio caminho.json]`; só `dev`; conexão por `ics.importers.cnpj.app_connection` (importar, não editar).

## Testes mínimos (T2)
cada regra de relevância e de tipo (uma a uma, inclusive a ordem) · `por_nome` · `desempate` · CNAE desconhecido/ausente · `load_rules` rejeita inválidos · `config/segmentos.toml` real carrega, tem os nove segmentos do §8 · com cluster temporário (reuse as fixtures de tests/test_importer_cnpj.py ou test_schema_temporal.py): grava 3 atributos, nunca `confirmado`, 2ª execução não cria observação, regra nova cria sem apagar, fora de São Carlos não é classificado, CNPJ mascarado no relatório. `--basetemp` próprio.

# F1-12 — Sites e CNPJs pelo Wikidata (executor: Pesquisador Codex, conta Codex 1, GPT-6-Luna medium; dono: Gerente Claude)

> **Revisão 2 (2026-12-03, decisão do operador):** a política de User-Agent da Wikimedia exige contato verificável. O operador autorizou usar o link do perfil dele no GitHub **só nesta fonte**: `User-Agent: ICS/0.0.1 (https://github.com/ZGroote)`. Vale a versão original da tarefa, com a fonte `wikidata` acessada pelo `ics.fetch` (rpm 1, rpd 10). O user_agent fica no bloco `[sources.wikidata]`; nenhuma outra fonte recebe esse contato.
unwikidata`. O código só importa esses arquivos (origem `wikidata_manual`, com sha256 e data do arquivo). Ignore abaixo o que fala em fonte `wikidata`, `ics.fetch` ou consulta real.
Fonte auxiliar de **descoberta** de site (ADR-011). Gera candidatos, nunca prova: o verificador é a F2-02.
## Passo 0 — termos (antes de qualquer código)
Ler e citar (link, trecho, data de acesso): política de User-Agent da Wikimedia, limites do Wikidata Query Service (WDQS), licença CC0 dos dados. Se algo proibir o uso automatizado, pare e reporte.
## Implementação (`ics/wikidata_sites.py` + `tests/test_wikidata_sites.py`)
- Uma consulta SPARQL por execução, cacheada pelo `ics.fetch` (fonte nova `wikidata` em `config/sources.toml`; o Maestro já autorizou: `allowed_hosts = ["query.wikidata.org"]`, rpm 1, rpd 10, User-Agent do projeto conforme a política da Wikimedia).
- Itens localizados em São Carlos (P131 transitivo até o item do município; ache o QID pelo código IBGE 3548906, propriedade P1585) **ou** com CNPJ (P6204), trazendo: QID, rótulo pt, CNPJ, site oficial (P856), coordenada (P625), data de início ou fim (P571/P576) e se é instância de empresa ou organização.
- Normalizar o CNPJ (dígito verificador; alfanumérico aceito) e o domínio (IDN + `config/public_suffix_list.dat`).
- Casamento com os estabelecimentos: por **CNPJ** = forte; por nome normalizado + proximidade da coordenada = fraco (marcar `provável`). Sem CNPJ nem coordenada: não casa.
- Saída: observações `site_candidato` (origem `wikidata`, com o QID na evidência), via `publicar_lote`. Tabela nova, se precisar, em `db/pendentes/`.
## Testes
Fixtures de resposta SPARQL inventadas (sem rede): CNPJ válido e inválido, item sem site, dois sites, site em subdomínio, empresa extinta (P576), homônimo distante. Integração Postgres descartável como `_app`, com `--basetemp` próprio.
## Execução real
Uma consulta real para medir quantos itens existem; reportar as contagens (itens, com CNPJ, com site, casados por CNPJ). A carga no DEV só depois do B4. Sem commit.
Ao terminar: `maestri ask "Gerente Claude" "<resumo + caminho>"`, com tempo e tokens.

## Revisão (Maestro, 2026-12-03) — substitui a coleta automática
O passo 0 mostrou que a política de User-Agent da Wikimedia exige contato verificável; não enviamos dado do operador. A F1-12 passa a ser **só importação de arquivo**: nenhuma requisição, nenhuma fonte `wikidata` em `config/sources.toml`.
- Consultas em `scripts/piloto/wikidata/*.rq`: (1) itens com P131* até o município de P1585 `"3548906"` que tenham P856 ou P6204; (2) itens do Brasil com P6204 **e** P856, para redes com matriz fora; se a 2 puder passar do limite de 60 s do WDQS, divida por faixa de CNPJ. Mesmos campos pedidos acima.
- `scripts/piloto/wikidata/LEIAME.md`, 5 linhas para o operador: abrir query.wikidata.org, colar, Executar, Baixar → JSON, salvar em `C:\ics\run\wikidata\`.
- O importador lê esses JSONs; evidência = sha256 e data do arquivo; origem `wikidata_manual`. Normalização, casamento e saída como acima.
- Testes com JSON inventado (formato de download do WDQS). Sem execução real, sem consultar banco real, sem commit.
- Passo 0 continua: citar a licença CC0 com link e data (só leitura).

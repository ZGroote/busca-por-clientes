# F1-12 — Sites e CNPJs pelo Wikidata (executor: Pesquisador Codex, conta Codex 1, GPT-6-Luna medium; dono: Gerente Claude)

> **Revisão 2 (2026-12-03, decisão do operador):** a política de User-Agent da Wikimedia exige contato verificável. O operador autorizou usar o link do perfil dele no GitHub **só nesta fonte**: `User-Agent: ICS/0.0.1 (https://github.com/ZGroote)`. Vale a versão original da tarefa, com a fonte `wikidata` acessada pelo `ics.fetch` (rpm 1, rpd 10). O user_agent fica no bloco `[sources.wikidata]`; nenhuma outra fonte recebe esse contato.
> - Consultas versionadas em `scripts/piloto/wikidata/*.rq`: (1) itens com P131* até o município de P1585 `"3548906"` que tenham P856 ou P6204; (2) itens do Brasil com P6204 **e** P856 (redes com matriz fora; se puder passar de 60 s no WDQS, divida por faixa de CNPJ). O código as executa; **o operador não faz passo manual**.
> - Teste obrigatório: o contato do operador aparece só na fonte `wikidata`; nenhuma outra fonte o envia.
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

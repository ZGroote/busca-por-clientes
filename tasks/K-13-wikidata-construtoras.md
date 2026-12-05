# K-13: construtoras e incorporadoras brasileiras no Wikidata (Bucha Antigravity 5)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler: `ics/wikidata_sites.py`, `scripts/piloto/wikidata/` e `config/sources.toml` (bloco wikidata, **só ler**).

## Escrever
`ics/construtoras/wikidata_construtoras.py`, a consulta em `scripts/piloto/wikidata/construtoras.rq`, `tests/test_construtoras_wikidata.py`. Reaproveitar funções de `ics/wikidata_sites.py` sem editá-lo. Sem dependência nova. Fixtures inventadas. Não commitar.

## Consulta
Itens do Brasil (P17=Q155) que sejam empresa de construção ou incorporadora imobiliária (classes e subclasses), com site oficial (P856); CNPJ (P6204) e sede quando houver. **Confira cada QID e propriedade abrindo a página no wikidata.org** e anote o link e a data em comentário no `.rq`; não use QID de memória. **Não execute a consulta no endpoint**: quem executa é o gerente ou o Maestro, depois da revisão.

## Regras
- Saída: registros com QID, nome, site normalizado, CNPJ validado ou nulo, classe que casou. Candidato a site, **não** titularidade confirmada.
- Sem CNPJ: não casar por nome automaticamente. CNPJ só de raiz: marcar como raiz.
- Excluir itens que sejam pessoa (Q5). Site que seja rede social/agregador: descartar como no módulo existente.
- Sem escrita em banco nesta tarefa. Respeitar o `fetch` da fonte `wikidata` (cache, limites, User-Agent já configurado).
- Declarar a limitação: Wikidata cobre sobretudo empresas grandes; ausência não significa nada.

Ao terminar: `maestri ask "Gerente Claude" "K-13 pronta: <resumo e saída dos testes>"`

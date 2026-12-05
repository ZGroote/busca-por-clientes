# K-12: metadados de duas fontes dos EUA (Pesquisador Codex)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler: `docs/research/eua-fontes-por-estado.md` e `docs/reviews/K-03-eua.md`.

## Fontes
1. Califórnia, DRE: lista mensal de pedidos de novos loteamentos/subdivisões.
2. Flórida, DBPR: registro de condomínios (dados públicos para download).

Para cada: URL exata do arquivo e da página; tamanho (listagem ou `HEAD`); formato; campos (dicionário ou cabeçalho publicado); o que cada data/situação prova; frequência e última publicação; licença/termos (citar o trecho); se permite automação (robots e termos); se há dado pessoal (nomes, e-mail, telefone) e como filtrar. **Só metadados: nenhum `GET` do arquivo de dados**, nem parcial. Sem cadastro, aceite ou login; bloqueou, pare. Registre cada requisição aos dois hosts.

Entrega: `docs/research/eua-metadados-ca-fl.md`. Link e data em cada afirmação; "testado" x "lido"; repositório público, sem nome de pessoa. Não commitar.

## Junto, duas correções curtas
- Em `docs/research/empreendimentos-fontes-nacionais.md`: o layout [gov.br/receitafederal/dados/cno-metadados.pdf](https://www.gov.br/receitafederal/dados/cno-metadados.pdf) **tem** `CNO_AREAS.CSV` com destinação (o pedido de retirar foi erro do gerente; ver `docs/reviews/K-09-cno-metadados.md`).
- Em `docs/research/cno-metadados.md`: aplicar as três correções da mesma revisão.

Ao terminar: `maestri ask "Gerente Claude" "K-12 pronta: <resumo, tempo/tokens>"`

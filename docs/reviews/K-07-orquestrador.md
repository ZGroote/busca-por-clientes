# Revisão K-07: orquestrador e canais

Gerente Claude, 2026-12-04. **Devolvida (2 correções).** Testes: os 47 de `tests/test_construtoras_*` passaram na minha execução.

1. **Telefone de pessoa passa.** `<footer><div>João da Silva</div><div><a href="tel:+5516999990000">WhatsApp</a></div></footer>` grava o número (testado). O filtro de nome vale só para o mesmo bloco. Exigência: descartar telefone quando houver nome de pessoa ou "corretor" no mesmo contêiner (rodapé, cartão), não só no bloco imediato; e todo link de WhatsApp/telefone rotulado com nome.
2. **Lista de supressão não pode ser criada vazia.** `suprimido` exige a tabela, que só nasce em `registrar`. Sem pedido algum, todo canal fica bloqueado para sempre. Criar comando explícito de inicialização (cria a tabela; **não** cria o segredo; nunca automático durante a coleta).

## Aceito
Fonte desabilitada sem requisição; HTML cifrado com falha fechada; e-mail só genérico do domínio; MEI e natureza desconhecida sem canal; retomada; relatório por cidade.

## Limitações a medir (não são defeito desta tarefa)
- Titularidade roda sem endereço, CEP e nome do município: `universo.py` (lado do Gerente Codex) não os entrega. Isso reduz confirmações em relação aos critérios congelados da ADR-012. **Precisa do Maestro.**
- O filtro conservador descarta telefone quando o bloco tem duas palavras com maiúscula ("São Carlos"): testado. Medir a perda no piloto.

## v2: aceita, com um ajuste meu
Os dois pontos foram corrigidos; testei páginas inventadas (nome em `div` vizinha, cartão, link rotulado, rodapé normal). Faltava a **tabela** (nome numa linha, telefone na outra): incluí `table` e `ul` nos contêineres de `canais.py` e dois testes. `python -m ics.construtoras.supressao inicializar` cria a lista vazia (**não executado**: é ato de operação; o segredo também precisa ser criado, fora do repositório).
O filtro erra para o lado de descartar (telefone junto de endereço ou título com maiúsculas se perde): medir no piloto. É heurística; layout não previsto ainda pode passar, então o gabarito do piloto deve conferir os telefones um a um. Aguarda commit do Maestro.

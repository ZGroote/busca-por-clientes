# Revisão K-09: metadados do CNO

Gerente Claude, 2026-12-04. Entrega: `docs/research/cno-metadados.md`. **Veredito: aceita com correções (abaixo valem sobre o texto).** Requisições: um `PROPFIND` (405); nenhum dado baixado.

## Correção de erro meu na K-08
O [layout em gov.br/receitafederal/dados](https://www.gov.br/receitafederal/dados/cno-metadados.pdf) (aberto por mim, 200) tem **cinco** arquivos: `CNO.CSV`, `CNO_CNAES.CSV`, `CNO_VINCULOS.CSV`, **`CNO_AREAS.CSV`** (categoria, **destinação** residencial uni/multifamiliar, comercial etc., metragem) e `CNO_TOTAIS.CSV`; `CNO.CSV` tem ainda `Localização`. O PDF de três arquivos que usei ([orientação tributária](https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/cadastros/cno/arquivos/cno-cadastro-nacional-de-obras-layout.pdf)) é outro, ao que tudo indica anterior (**não verificado**: nenhum traz data). A afirmação da K-08 de que não há destinação, que **eu exigi**, está errada. O primeiro texto do pesquisador estava certo.

## Correções no texto
1. `https://arquivos.receitafederal.gov.br/cno/cno-metadados.pdf` respondeu **404** na minha leitura (2026-12-04): citação **não confirmada**.
2. Decreto 8.777: a definição "acessíveis ao público, legíveis por máquina, licença aberta" é do art. 2º, III; o art. 4º trata da livre utilização.
3. A "diferença conflitante" entre layouts é entre os dois PDFs de gov.br citados acima.

## Resultado
URL do arquivo, tamanho, datas, cabeçalhos e frequência: **não localizados**. O limite do executor é **por fonte** (`ics/fetch.py`): um `sources.cno` no mesmo host **somaria** orçamento ao `receita_cnpj`; a habilitação precisa de teto conjunto por host.
**Falta para habilitar:** a URL (abrir o conjunto em dados.gov.br num navegador, ato do operador ou meu com OK) e o teto por host.

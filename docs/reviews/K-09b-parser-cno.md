# Revisão K-09b: parser do CNO

Gerente Claude, 2026-12-04. **Devolvida: defeito grave.** Conferido contra o [layout de 5 arquivos](https://www.gov.br/receitafederal/dados/cno-metadados.pdf).

1. **Papéis trocados** (testado: 0064 sai `proprietario_do_imovel`). Correto: 0070 proprietário do imóvel; 0057 dono da obra; **0064 incorporador**; 0053 PJ construtora; **0111 sociedade líder de consórcio**; 0109 consórcio; **0110 construção em nome coletivo**. Os testes confirmaram o erro: escrevê-los a partir do layout, não do código.
2. **Cabeçalhos padrão não seguem o layout**: a coluna do nome da obra é `Nome` e a do número é `Número do logradouro` (testado: saem vazios, sem erro); `Tipo de Obra`, `Tipo de Area`, `Tipo de Área Complementar` diferem em maiúsculas. Comparar sem depender de caixa e acento; coluna de nome da obra ausente deve ser erro.
3. **`CNO_TOTAIS` errado** (testado: `CNOHeaderError` com o formato do layout). São quatro colunas: `Total de obras`, `Total de cnaes`, `Total de áreas`, `Total de vínculos`.
4. **CNPJ sem dígito verificador** (testado: `00012345678901` aceito). Validar DV (já existe `normalize_cnpj` em `ics/wikidata_sites.py`), inclusive alfanumérico: um CPF preenchido com zeros não pode passar.
5. Na proposta: o teto por host **já existe** (K-14, bloco `[hosts]`); o pacote oficial é **um ZIP de 342.141.635 bytes** (`docs/reviews/K-09-cno-metadados.md`). Atualizar o texto e os valores propostos.

## A conferir no arquivo real
Se o NI vier numérico sem zeros à esquerda, CNPJs iniciados em 0 serão descartados em silêncio abaixo do limiar de 20%: registrar a contagem por comprimento (sem valores).

## v2: aceita
Reconferido com dados inventados: papéis corretos; `Nome` e `Número do logradouro` preenchidos; `CNO_TOTAIS` do layout aceito; DV errado recusado. Os 18 testes de CNO e CRM passaram na minha execução. A proposta `[sources.cno]` (enabled=false) usa o teto por host e o ZIP medido.
Ressalvas para a habilitação: nomes reais dos cabeçalhos, codificação, separador e zeros à esquerda do NI seguem **não verificados** (conferir no primeiro arquivo antes de gravar qualquer coisa); com arquivos auxiliares, os CNOs de pessoa jurídica ficam todos em memória: medir. Os valores propostos de `rph`/`rpd` precisam de OK do Maestro. Aguarda commit.

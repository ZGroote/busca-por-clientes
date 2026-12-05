# K-09b: parser em streaming do CNO (Bucha Antigravity 4)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler: `docs/research/cno-metadados.md`, `docs/reviews/K-09-cno-metadados.md`, ADR-013, e o layout [cno-metadados.pdf](https://www.gov.br/receitafederal/dados/cno-metadados.pdf) (5 arquivos). **Nunca baixar o arquivo de dados.** Só fixtures inventadas (CNPJs e CPFs fictícios).

## Escrever
`ics/construtoras/cno.py`, `tests/test_construtoras_cno.py`, `docs/construtoras/cno-fonte-proposta.md`. Sem dependência nova, sem rede. Não editar `config/`. Não commitar.

## Regras
- Entrada: iteráveis de linhas por arquivo; uma passada; saída por gerador. Nada de linha bruta em disco nem em memória além dos selecionados.
- Colunas **pelo nome do cabeçalho**, com mapa explícito (os nomes reais dos cabeçalhos não foram vistos: declarar isso). Coluna esperada ausente ou NI com formato inesperado em massa: **erro**, não saída vazia. Codificação como parâmetro.
- **Descartar antes de qualquer gravação** toda linha sem CNPJ válido no NI (vazio, 11 dígitos, outro): só `[A-Z0-9]{12}[0-9]{2}` com 14 posições. Nenhum CPF em saída, log, exceção ou contador com valor. Vale também para o NI de `CNO_VINCULOS`.
- Nome da obra e nome empresarial passam pelo filtro de nome de pessoa/CPF de `ics/importers/cnpj.py`; complemento e caixa postal não são guardados.
- `CNAES`, `AREAS` e `VINCULOS` só para CNOs já selecionados; `AREAS` pode faltar (layout antigo): registrar.
- Guardar qualificação (0064, 0053, 0057, 0070, 0109–0111) como papel declarado, sem inferir construtora/incorporadora; situação e data; destinação.
- CNO é **sinal** (obra cadastrada, não lançamento). `ATIVA` não vira `em_execucao`: sair como `situacao_cadastral_cno`, sem preencher as 3 dimensões.
- Conferir contagens com `CNO_TOTAIS` quando houver.

## Proposta (no .md)
Bloco `[sources.cno]` com `enabled = false`; como dividir o teto por host com `receita_cnpj` (o limite do executor é **por fonte**); e se dá para cumprir "streaming, nunca mais de 1 GB parado" caso o pacote seja ZIP (o que depende de URL e tamanho ainda **não localizados**).

Ao terminar: `maestri ask "Gerente Claude" "K-09b pronta: <resumo e saída dos testes>"`

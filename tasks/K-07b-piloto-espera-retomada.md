# K-07b: o piloto aguarda e retoma (Bucha Codex T1)

Gerente Claude, 2026-12-04. Aprovada pelo Maestro. Branch `construtoras`. Regra 15 do `AGENTS.md`.

## Escrever só
`ics/construtoras/piloto.py` e `tests/test_construtoras_piloto.py`. **Não tocar** em `ics/fetch.py`, `config/sources.toml`, `site_verifier.py`, `inventario.py` nem em nada do host da Receita (há execução longa em curso). Se a correção exigir mudar `inventario.py` ou `site_verifier.py`, pare e diga o quê. Sem rede, só fixtures inventadas, sem commit.

## Defeito atual (lido no código)
`SiteTemporarilyUnavailable` (429/Retry-After) vira pendência gravada; a retomada só refaz empresa com `fonte_desabilitada`, então nunca refaz essa.

## Exigido
1. **429, Retry-After ou `FetchDeferred`: aguardar até o horário indicado e continuar.** Nunca derrubar o processo. Vale para verificação (inclusive `robots.txt`) e inventário (a pendência que `inventariar` devolve também conta). Sem horário informado: espera padrão declarada no código. Relógio e espera injetáveis nos testes.
2. Espera muito longa ou repetida: limite declarado de tentativas por empresa; estourado, a empresa fica como **pendência temporária** e o piloto segue para as outras. Respeitar sempre o Retry-After: nunca tentar antes.
3. **Retomada refaz pendência temporária** e só ela (e `fonte_desabilitada`). Bloqueio (401/403, robots), supressão e orçamento de páginas esgotado **não** são temporários.
4. **Checkpoint por empresa** em disco, atômico, também quando o processo é interrompido durante uma espera. Nada de resultado só em memória.
5. Pendência temporária e falha continuam contadas no relatório de cobertura; não sumir da estatística.
6. Refazer uma empresa não pode furar o orçamento por domínio (5 páginas de verificação + 12 de inventário em 30 dias) nem o intervalo de 10 s. Se a repetição esbarrar no orçamento, mostrar isso no resultado, sem aumentar limite.

## Conta de cota (regra 15a)
Pior caso do primeiro lote: **20 sites × até 17 páginas = 340 requisições** (5 + 12 por domínio), 10 s entre requisições ao mesmo domínio. Em série, no máximo cerca de 57 min de intervalos (340 × 10 s), mais tempo de resposta e esperas de Retry-After. `robots.txt` e redirecionamentos: diga se contam no orçamento e some-os à conta. As fontes `site_*` não têm teto por hora ou dia em `config/sources.toml`; sites diferentes no mesmo servidor não são somados por host: registre como limite. Imprimir essa conta no início da execução.

## Testes
429 seguido de sucesso aguarda o tempo pedido e publica; interrupção na espera preserva o que já passou; retomada refaz só a temporária; limite de tentativas; 403 não é refeito.

Ao terminar: `maestri ask "Gerente Claude" "K-07b pronta: <resumo, testes, tempo/tokens>"`

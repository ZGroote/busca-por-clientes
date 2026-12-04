# P-01 — Revisão (Gerente Claude, 2026-12-04)

## Rodada 1: devolvida
1. A página lê `e.segment`; o dado chama `segmento`. Filtro de segmento, ficha e comparação saem vazios. O teste não pega porque só procura textos no HTML.
2. Tamanho: o LAB tem dezenas de milhares de estabelecimentos. Embutir fatos e evidências de todos gera um HTML que não abre ("não pode pesar no PC"). Agregue visão geral, cobertura, mapa e qualidade em Python sobre todos; ficha, comparação, evidências e oportunidades só para quem tem observação de site, está no `resultado.csv` do piloto ou tem site candidato, com teto (500) e aviso de quantos ficaram de fora. Avalie oportunidades só nesses e leia os TOML uma vez, se a função permitir.
3. Cobertura por segmento/região deve contar só ativos e elegíveis (a visão geral mostra o total à parte).
4. (Retirado: a tabela real é `agent_task`; o código está certo, o nome na tarefa estava errado.)
5. Teste: executar o JavaScript com um DOM mínimo em `node` (ou, no mínimo, verificar que as chaves usadas pela página existem nos dados) e um caso acima do teto.

## Rodada 2: aceita
2 testes passam; a página usa `segmento`; detalhes limitados a 500 com aviso, agregados sobre todos. Falta medir tempo de geração e tamanho do HTML com os dados do LAB.

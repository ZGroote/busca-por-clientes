# F1-07f — Diagnóstico de `estado_em` (R13, passo 0)

2026-12-03, Gerente Claude. Cluster temporário PG 17.12 com a configuração padrão do DEV (`work_mem` 4 MB, `shared_buffers` 256 MB) e cópia de 2023-05..07 (1.923.149 observações, 186.128 entidades, 280.950 presenças; `verification` vazia). Função medida: a vigente (0103).

## Causa
`EXPLAIN (ANALYZE, BUFFERS)` em 1/16 das entidades: 46,9 s, dos quais cerca de 42 s na projeção de `per_source`, ou seja, uma chamada de `temporal_last_confirmation` por linha (112.789 chamadas, cerca de 0,38 ms e 47 buffers cada). É função SQL com `SET search_path`, que o planejador não expande. **Não é falta de índice nem junção quadrática.**

## Correção testada (sem materializar)
Mesma regra de confirmação calculada em conjunto, dentro de `estado_em` (uma passada em presença e verificação, janela para o bloqueio por declaração posterior).

| Medição (cidade inteira, 1.805.486 linhas) | Tempo |
|---|---|
| atual, para tabela temporária, `work_mem` 256 MB | 528,3 s |
| em conjunto, mesma condição | 67,8 s |
| em conjunto, contagem, `work_mem` 4 MB | 95,5 s |
| em conjunto, contagem, `work_mem` 256 MB | 75–77 s |
| em conjunto, 5 atributos filtrados na entrada, 4 MB / 256 MB (468.824 linhas, 186.128 entidades) | 18,9 s / 13,5 s |

**Equivalência:** `EXCEPT ALL` nos dois sentidos = 0 linhas diferentes; 1.390.565 linhas confirmadas por presença posterior exercitam esse caminho.

**Não coberto pelos dados reais:** verificação (tabela vazia), bloqueio por declaração posterior ainda não vigente, correção, lote não publicado. Exige o teste diferencial randomizado antes de aceitar.

**Não medido:** o efeito da ordem por `referencia` e do intervalo Simples/MEI (0105 pendente); o crescimento até 43 meses. A presença cresce a cada mês (cerca de 4 milhões de linhas ao fim do B4), então o tempo vai subir.

## Recomendação
Levar para a 0105 a confirmação em conjunto e o filtro de entidade/atributo; **retirar a materialização** (parte 3 escrita pelo T1, nunca aplicada em banco real; o T1 mediu publicação de 64–77 s em 100 mil pares de fixture). Reavaliar materializar só se, depois do B4, a consulta da cidade passar do aceitável.

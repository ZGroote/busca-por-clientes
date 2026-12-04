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

## Resultado da implementação (0105 final)
A primeira reescrita do T1 era correta, mas passava de 8 minutos em 1/16 dos dados reais: o planejador estima 1 linha nas CTEs e escolhia `Nested Loop` em `per_source` e na junção com `conflicts`. Correção: `SET enable_nestloop = off` na função e `temporal_inicio_intervalo` chamada só para Simples/MEI. Decisão pequena e reversível, tomada aqui.

Nos mesmos dados: cidade inteira 76,8 s (4 MB) / 66,4 s (256 MB); 5 atributos 20,2 s; 1 entidade 0,2 s; 0103 × nova: 1.805.486 linhas, zero diferenças nos dois sentidos. Os testes sintéticos pequenos não pegavam a regressão de plano: **medir de novo em dados reais com 12+ meses antes de aplicar**, e cluster de medição é apagado ao fim (disco).

**Na medição com 12+ meses (decisão do Maestro):** medir também **sem** `SET enable_nestloop = off`, com `ANALYZE` em dia, para ver se a estimativa já corrige o plano. 0105 commitada em 63a6aae (atalho aceito e registrado).

## Condição 2: medição com 12 meses (Gerente Claude, 2026-12-03, 23:5x)

Cópia consistente do DEV com 12 meses publicados (2023-05..2024-04): 2.157.702 observações, 197.299 entidades; 0105 aplicada; `VACUUM ANALYZE` em dia. Cluster descartável apagado ao fim (3,2 GB; C: voltou a 20 GB livres). A máquina rodava o B4 e a carga do LAB ao mesmo tempo: tempos são limite superior.

| Consulta (`work_mem` 4 MB salvo indicação) | com `enable_nestloop=off` | sem o `SET` |
|---|---|---|
| 1 entidade | 0,9 s | 0,7 s |
| 100 entidades | 1,0 s | 3,4 s |
| cidade, 5 atributos | 28,2 s | 25,4 s |
| cidade inteira, 256 MB | 78,7 s | 81,4 s |
| cidade inteira, 4 MB | 89,2 s | 94,8 s |

Igualdade com × sem o `SET` na cidade inteira: 1.989.244 linhas, 0 diferenças nos dois sentidos. Não repeti a comparação com a 0103 (linha a linha) nesta escala.

De 3 para 12 meses a cidade inteira foi de 66–77 s para 79–89 s (cargas concorrentes diferentes nas duas medições). Sem o `SET` não houve a explosão quadrática vista no diagnóstico; com estatísticas em dia os tempos da cidade empatam, e só o filtro de 100 entidades piora (3,4×). **Recomendação:** manter o `SET` como está na 0105 (não piora nada medido e protege quando as estatísticas estão velhas, caso não medido aqui); materialização continua desnecessária.

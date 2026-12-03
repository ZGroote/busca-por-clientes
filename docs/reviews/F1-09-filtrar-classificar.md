# F1-09 — Revisão: filtrar e classificar
Gerente Claude, 2026-12-03. Executores: Antigravity 3 (regras), Codex T1 (código, 222 s; correção de codificação), Codex T2 (testes, 09:52); tokens indisponíveis.

## Decisão do operador (2026-12-03)
Todos os segmentos são possíveis clientes. A tabela de relevância foi aprovada como está, mas **relevância = ordem de prioridade da fila de investigação, nunca filtro**. Nenhum segmento sai do mapeamento por relevância baixa. `nao_aplicavel` só para situação não ativa e naturezas sem cliente possível (órgão público, condomínio, associação, holding).

Aplicação: naturezas `1*`, `5*`, `3085`, `3999` e segmento `holdings_sem_operacao` (holdings, participações, fundos e CNAE de condomínio predial). Saem de `nao_aplicavel` as demais `3*` (cartório, fundação, religiosa, sindicato, partido, serviço social autônomo etc.) e `4090`. Os números das execuções abaixo são anteriores a essa mudança.

## Código e testes: aceitos
- 91/91 códigos e descrições da 1ª versão conferem com a lista oficial do IBGE (1.332 subclasses).
- Quebra proposital (minha): 15/15 pegas, controle passa.
- Falha só na execução real: `ics_dev`/`ics_lab` são **WIN1252**; a conexão herdava a codificação e o JSON quebrava. Corrigido em `app_connection` (`client_encoding=UTF8`); teste em banco WIN1252 pedido ao T2.

## Execução real em DEV (run 7, regra `1-9aae3b66ed19`, 724 s)
Dados publicados no momento: **só 2023-05**. 93.086 estabelecimentos de São Carlos; **41.505 ativos**.

| Ativos | Contagem |
|---|---|
| relevância alta / média / baixa / não aplicável | 5.559 / 6.300 / 27.902 / 1.744 |
| físico provável | 10.950 |
| sem operação verificável | 3.884 |
| digital provável | 435 |
| não verificado | 26.236 |
| segmento `outros` | 28.057 (68%) |

Relatório com contagens e amostras mascaradas: `C:\ics\state\classify\dev\f109-2026-12-03.json`.

## 2ª rodada (run 8, regra `2-08ee826d847d`)
116 subclasses mapeadas (descrições conferidas com o IBGE, 0 divergências). Ativos: relevância alta 5.559 / média 9.140 / baixa 25.062 / não aplicável 1.744; físico provável 13.424, sem operação verificável 4.829, digital provável 435, não verificado 22.817; `outros` **15.887 (38%)**, antes 68%. Relatório: `C:\ics\state\classify\dev\f109-v2-2026-12-03.json`.

## 3ª execução, com a decisão do operador (run 10, regra v3, meses 2023-05 e 2023-06)
`prioridade_fila` (alta 1, média 2, baixa 3, `nao_aplicavel` fora) e testes com o arquivo real: baixa elegível, cartório e religiosa elegíveis; 44 passed (T2). Ativos: **41.809**; alta 5.600 / média 9.200 / baixa 25.519 / não aplicável **1.490** (natureza 1.274 + holdings 216). **Elegíveis para a fila: 40.319.** Físico provável 13.498, sem operação verificável 4.869, digital provável 436, não verificado 23.006; `outros` 15.970 (38%). A fila em si ainda não existe: quando existir, deve usar `prioridade_fila`. Relatório: `C:\ics\state\classify\dev\f109-v3-2026-12-03.json`.

## Ressalvas
1. 38% dos ativos ainda em `outros` (cauda de códigos menos frequentes). As amostras por segmento ainda não foram conferidas por pessoa.
2. Reclassificar depois que o B4 chegar a 2026-11.
3. `estado_em` domina o tempo (12 min com um mês só).
4. `ics_*` em WIN1252: caracteres fora dessa tabela não podem ser gravados. Decidir (infra) se OPS nasce em UTF-8.

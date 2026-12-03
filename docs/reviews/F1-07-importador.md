# F1-07 — Revisão do importador CNPJ
Gerente Claude. Executores: Codex T1 (código), Codex T2 (testes).

## Rodada 1 — devolvido
Testado: 122 passed, 1 skipped, 1 failed (`test_fetch` exige todas as fontes desabilitadas). Código lido por inteiro.

1. **D1 (origem: meu contrato).** `conhecidos` = todas as entidades. Se a carga no banco falha depois de alguns lotes, as entidades ficam, o conjunto muda e **os 21 arquivos (~7 GB) são baixados de novo**. Correção: `conhecidos` = estabelecimentos presentes em snapshots **publicados** (`establishment_seen` + run publicado).
2. **D2.** Mês da data de extração só é conferido depois de baixar tudo. Conferir em cada arquivo, logo no cabeçalho do membro, e parar.
3. `test_fetch.py`: a asserção deve passar a exigir **exatamente** `receita_cnpj` habilitada (decisão do Maestro), as demais desabilitadas.

## Rodada 2 — **aceito com ressalvas**
D1, D2 e `test_fetch` corrigidos. Quebra proposital: cada regra desfeita é pega pelo teste correspondente, inclusive D1 e D2. Única sobrevivente real: ordem dos CNAEs secundários no código (o banco já impõe a ordem; redundante). `test_05`/`test_07` não tiveram mutação própria.
Antes da execução real, sondei o servidor com 3 requisições pela porta única: listagem (37 arquivos), `Municipios.zip` inteiro pelo leitor ZIP (7079 = SAO CARLOS) e cabeçalho do `Estabelecimentos0.zip` (ZIP64).

## Execução real 1 — `--env dev --mes 2026-11` (2026-12-03, 08:56:13–09:44:10Z), exit 0
- Publicado, `run_id=1`, referência 2026-11-14. 2.876 s; 7.171.439.137 bytes; pico RAM 168 MiB; recorte+manifesto no HOT 8,1 MB.
- Linhas lidas/mantidas: relatório completo em `C:\ics\state\import\dev\2026-11\relatorio.json`. Estabelecimentos 74.373.417 lidas / 121.313 mantidas.
- São Carlos: **121.313** estabelecimentos; ativos **48.251**; baixados **57.310**; outras situações 15.752. Empresas ausentes 0. Todos com UF SP / município 7079.
- Banco `ics_dev`: 886 MB (observation 815 MB, 1.803.765 linhas). C: foi de 13 GB para 11 GB livres.
- Reimportar o mês: `ja_publicado`, 0 bytes.
- Minimização conferida no recorte em disco: colunas 22–28 vazias; qualificação/capital vazios; nenhum CPF em razão social de pessoa natural.

## Ressalvas
1. **11 estabelecimentos têm e-mail dentro de `nome_fantasia`** (importado, contraria o espírito da ADR-008); 31 nomes (fantasia ou razão de não-pessoa-natural) têm sequência de 11 dígitos (CPF ou telefone: não verificado). Precisa de decisão **antes do backfill**.
2. `estado_em` do mês inteiro (1,8 M linhas): **245 s**. Linear, mas lento para uso interativo; `consolidar()` usa a mesma consulta (não medido).
3. **Backfill não roda no DEV como está:** 2026-11 já publicado e o importador recusa meses anteriores (ADR-009 R2). Ou zera o DEV, ou faz no OPS (vazio).
4. Backfill estimado (extrapolado, não medido): ~45 min/mês, 30–35 h, ~267 GB. Crescimento do banco nos meses seguintes: não medido.
5. `csv` estrito: um mês antigo com aspas malformadas pararia o mês.
6. Progresso só aparece no fim (sem log por arquivo).
7. Referência é a data de extração (14/11), não o dia 1º.
8. Recorte em disco e no HOT é minimizado (aprovado pelo Maestro).

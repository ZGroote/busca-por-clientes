# F2-03 — Revisão da página de rotulagem (`scripts/piloto/gabarito.py`)

**Rodada 1: devolvida.** Campos e links corretos, sem vazamento de coluna extra, conteúdo inserido por `textContent`. Problemas no cronômetro (campo `tempo_segundos`):
1. Pausa com a aba oculta: o clique num link abre outra aba, então o tempo de pesquisa, que é o que se quer medir, não conta.
2. `Math.floor` do intervalo a cada tick de ~1 s com `lastTick` reiniciado: tick de 999 ms soma zero (subcontagem sistemática).
3. Clicar num link não ativa a linha: o tempo vai para a linha anterior.
4. Conta na primeira linha desde a abertura da página, sem nenhuma ação, e segue contando em linha já concluída.

**Rodada 2: aceita.** Os 4 pontos corrigidos (lidos no código); 2 testes passaram e `node --check` no JavaScript gerado passou (relato do executor). **Não testado num navegador:** o operador deve conferir cronômetro, retomada e exportação com as primeiras 2–3 linhas antes de rotular as 100. Limite conhecido: aba esquecida aberta numa linha incompleta continua contando. Falta gerar o CSV de entrada com a amostra (ADR-011), que não é desta tarefa.

Conferido por mim: `node --check` no JavaScript gerado passa. O executor corrigiu o próprio relato (a primeira extração tinha falhado).

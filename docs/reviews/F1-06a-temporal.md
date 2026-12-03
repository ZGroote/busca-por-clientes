# F1-06a — Revisão do núcleo temporal
Gerente Claude, 2026-12-03. Implementação: Codex T1. Testes: Codex T2 (escritos a partir do contrato).

## Rodada 1 — **devolvido**
Testado: 20/20 testes do T2 passam; `migrate.ps1` (validador) aceita 0100–0102; `override.py --help` roda de fora do repo; geo e relação funcionam. Os três defeitos abaixo **passam pelos 20 testes**. D1 e D2 vêm do meu contrato.

- **D1 (testado). `pessoa_juridica` nunca é confirmada.** Presença só existe para estabelecimento. Razão social observada JAN, FEB, MAR e mudada em ABR: janela `(JAN, ABR]`, correta seria `(MAR, ABR]`; e vira `desatualizado` para sempre. Corrigir: para `pessoa_juridica`, em fonte `por_presenca`, vale a presença de qualquer estabelecimento com o mesmo CNPJ básico (índice para a busca).
- **D2 (testado). Lote falho bloqueia a reimportação:** `snapshot_real_idx` → `UniqueViolation` no mesmo mês. Vale também para `verification_natural_key`. Corrigir: chaves por lote; continua proibido **publicar** dois snapshots reais da mesma `(fonte, referencia)` (garantido também com dois lotes concorrentes).
- **D3 (testado). `estado_em` é quadrático:** 2.500 observações 7,4 s; 10.000 121 s. Corrigir: meta de 100.000 observações (20.000 entidades × 5 atributos, Receita, com presença) em menos de 60 s nesta máquina, e crescimento aproximadamente linear (medir 10k, 40k, 100k). Sem mudar semântica nem os 20 testes.

## Ressalvas (não corrigir agora)
1. `publicado_em` é o instante do `publicar_lote`, não do commit: publicar em transação própria e curta (não é imposto).
2. Redigir não apaga a evidência bruta apontada por `evidence_sha256`, nem `evidence_ref` de verificações.
3. Export do audit vai ao HOT; só vira cópia independente quando o COLD for ligado. Sem comando para reexportar se falhar.
4. Voltar a um conteúdo antigo de configuração não o torna vigente.
5. Idade em dias usa o fuso da sessão.
6. Cluster de teste usa `trust` em 127.0.0.1 (dados sintéticos). Interromper o pytest à força deixa o servidor temporário rodando.

## Rodada 2 — D1, D2 e D3 corrigidos; **devolvido um ponto**
Testado: 106 passed, 1 skipped; sondas de D1 e D2 corretas; `estado_em` com estatísticas: 10.000 observações 1,2 s, 100.000 11,8 s.

- **D4 (testado).** Sem `ANALYZE` (situação logo após carga em lote, antes do autovacuum), `estado_em` passa de 90 s já com 10.000 observações. `SET enable_nestloop=off` não resolve (100.000 ainda estoura). A role app não pode fazer `ANALYZE`. Corrigir: `publicar_lote` atualiza as estatísticas de `entity, observation, verification, snapshot, establishment_seen, ingestion_run` por função `SECURITY DEFINER` (search_path fixo, `EXECUTE` só para a app), **antes** do `UPDATE` que define `publicado_em`. Medir 10k e 100k **sem** `ANALYZE` manual.
- Nota: duas medições minhas anteriores (inclusive a de D3) foram sem estatísticas; o quadrático medido incluía este efeito.

## Rodada 3 — **aceito com ressalvas**
Testado: suíte completa 107 passed, 1 skipped (agy manual); 23 testes temporais. `estado_em`: meu 100.000 observações 11,8 s com estatísticas (antes da D4); T1, pelo `publicar_lote` e sem `ANALYZE` manual: 10k 1,6 s, 100k 16,6 s (não repeti depois da D4; a D4 é coberta por `test_23` e mutação).

**Quebra proposital (testado):** cada regra desfeita numa cópia; o teste correspondente tem de falhar. 42 mutações válidas, todas pegas na versão final dos testes. Na primeira passada sobreviveram 2 (test_07) e depois 2 (test_12), por camadas redundantes; testes reforçados. Descartei 5 mutações minhas mal feitas (removiam também os grants) e as refiz só com os triggers.

**Interpretações que fixei:** incerto só em `min < data < max` (confirmado pelo Maestro); `min` nulo não vale antes de `max`; sem confiança numérica; precedência sem desempates.

**Ressalvas (além das 6 da rodada 1)**
7. Migrações **não aplicadas** nos bancos reais (OPS/DEV/LAB); só em cluster descartável. Passam no validador do `migrate.ps1`. PostGIS precisa existir antes.
8. `published_snapshot` (tabela auxiliar não prevista no contrato) garante um snapshot real publicado por fonte+mês.
9. Importador precisa processar meses em ordem crescente (não imposto) e publicar em transação própria e curta.
10. Escala medida só com 1 mês e valores iguais; 43 meses de histórico: **não verificado**.
11. Regras R8 no schema se limitam a `pertence_ao_recorte`; o filtro de streaming é do importador.

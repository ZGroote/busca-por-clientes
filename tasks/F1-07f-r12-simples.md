# F1-07f — R12 por referência do snapshot e Simples/MEI como intervalo

Origem: `docs/DECISIONS.md` (R12, "Pendente, para robustez"). Executor: Codex T1 (código); testes: Codex T2.
**Nada entra em banco real antes do fim do B4.** A migração fica em `db/pendentes/` (ADR-001); `db/migrations/0104` e anteriores não são editadas. O backfill roda de cópia congelada.

## 1. Migração `db/pendentes/0105_r12_referencia.sql`
- Entre candidatos da **mesma fonte** e atributo, ordenar por `referencia DESC`, depois `publicado_em DESC`, depois `valido_desde_max DESC`, `id DESC`.
- Aplicar em todo lugar de `0103` que escolhe "o mais recente" da mesma fonte (ao menos `estado_em` e a deduplicação do registro; conferir os demais). `CREATE OR REPLACE` das funções inteiras, sem mudar assinatura nem permissões.
- `conhecido_ate`, correções (R10), incerteza (R3) e precedência entre fontes (R11) não mudam.

## 2. Simples/MEI como intervalo (`ics/importers/cnpj.py`, `EXTRACTOR = "cnpj-v5"`)
Colunas do Simples: opção, data de opção, data de exclusão (idem MEI).
- `S`: verdadeiro a partir da data de opção (como hoje).
- `N` com as duas datas válidas e exclusão >= opção: verdadeiro de opção até a exclusão e falso a partir dela. `estado_em(data)` dentro do intervalo responde verdadeiro; a partir da exclusão, falso.
- `N` só com exclusão, ou sem datas, ou datas incoerentes: como hoje; não inventar início.
- **Idempotência**: o mês seguinte com os mesmos dados grava **zero** observações novas de `opcao_simples`/`opcao_mei`, também para o par do intervalo; `--from-recorte` repetido idem. Reopção (S depois de excluído) e mudança de data continuam registradas.

## Aceite
Cluster temporário com fixtures inventadas; testes devem aplicar as migrações e depois a pendente. Casos: referência mais antiga publicada depois não vence; mesma referência, publicação mais nova vence; consulta com `conhecido_ate` antigo; intervalo antes/dentro/depois; zero observações novas no mês seguinte; reopção; suíte completa sem a pendente continua passando.

## 3. Estado atual materializado (decisão do Maestro, prioridade) — na MESMA migração `db/pendentes/0105`
- `consolidated_attribute` (existe em 0100; `consolidar()` em 0102) passa a ser mantida por `publicar_lote`: recalcula as (entidade, atributo) afetadas pelo lote, na mesma transação da publicação. Colunas que faltarem para um consumidor (ausência, fonte, estado, incerteza, última confirmação) entram por `ALTER TABLE ADD COLUMN`.
- **Equivalência obrigatória**: para fixtures com R3 (janela incerta), R12 (referência/publicação), intervalo Simples/MEI, correção (R10), duas fontes (R11) e ausências, a leitura atual do cache é igual a `estado_em(hoje, agora)`, depois de cada publicação.
- **Tempo passando**: `desatualizado`, data efetiva futura, fim de janela e confirmação por presença mudam o resultado sem lote novo (ou para entidades fora do lote). Resolva sem cache velho (calcular na leitura ou marcar `reavaliar_em` e ter uma função que atualiza) e teste isso. Mudança de `resolution_config` → reconstrução completa.
- Consulta histórica continua em `estado_em`, que ganha filtro opcional por entidades e por atributos **aplicado dentro da função** (antes das janelas). Chamadas atuais continuam funcionando; permissões preservadas.
- Meta: estado atual da cidade inteira (~100 mil estabelecimentos) em segundos. O benchmark em dados do DEV é do gerente; você mede em fixtures geradas (informe volume e tempos, inclusive o custo extra em `publicar_lote`).
- Não migrar os consumidores (classify, territorio, cnefe, importador) agora; entregue a leitura pronta (view ou função) e diga como cada um a usaria.
- Registre no comentário da migração que o intervalo Simples/MEI usa `evidence_ref` (`receita:opcao-desde:`) como dado.
Escreva a migração de uma vez no arquivo final (o T2 a aplica em testes enquanto você trabalha: nunca deixe meio escrita).

## 4. Substitui a seção 3 (decisão do Maestro, 2026-12-03, R13)
A materialização está **cancelada**. Diagnóstico: `docs/reviews/F1-07f-diagnostico.md`.

**Bucha Codex T1** (só `db/pendentes/0105_r12_referencia.sql`):
- Retire tudo da parte 3 (colunas novas, `temporal_reavaliacao`, `temporal_atualizar_cache`, `publicar_lote`, `consolidar`, gatilho, `estado_atual`, reconstrução final). A 0105 não redefine esses objetos.
- Dentro de `estado_em` (5 parâmetros), calcule a última confirmação **em conjunto**, sem chamar `temporal_last_confirmation` por linha. Protótipo sobre a 0103, medido e equivalente (arquivo temporário, já removido). **Atenção:** a ordem de "declaração posterior" tem de ser a da 0105 (referência, publicação, data efetiva, id), igual à de `temporal_last_confirmation` da 0105, não a do protótipo.
- Mantenha o filtro de entidade/atributo na entrada (presença de PJ continua vindo das filiais mesmo filtrando só a PJ), a chamada de 3 parâmetros, permissões e `temporal_last_confirmation` para o importador.
- Grave o arquivo de forma atômica (o T2 o aplica enquanto testa).

**Bucha Codex T2** (só `tests/`):
- Remova os testes de materialização que existirem.
- Teste diferencial randomizado com **semente registrada** e milhares de casos: a nova `estado_em` contra `tests/sql_oraculo_estado_em_linha.sql` (0105 linha a linha, aplicado no descartável depois da 0105), `EXCEPT ALL` nos dois sentidos.
- E contra a `estado_em` da **0103** nos casos em que as duas semânticas coincidem (referência, publicação e data efetiva na mesma ordem dentro da fonte, sem intervalo Simples/MEI).
- Os casos têm de gerar: **verificações sintéticas** (confirmado e não confirmado, de lote publicado, não publicado e falho), presença com lacuna, presença de PJ pelas filiais, declaração posterior ainda não vigente (bloqueio), correção, ausências, valor `desconhecido`, várias fontes, várias datas e cortes de conhecimento, filtros de entidade e atributo. Conte e imprima quantos casos exercitam cada caminho; caminho com zero casos é falha do teste.

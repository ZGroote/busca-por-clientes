# F1-07b — contrato até o passo B1 (complementa tasks/F1-07b-backfill.md). B2/B3 ficam para depois.
**Donos.** T1: `ics/importers/cnpj.py`. T2: `tests/` (fixtures e testes). Sem commit, sem rede externa, ninguém executa contra a Receita nem toca nos bancos reais.

## T1
**A. Saneamento de nomes** (razão social de **todas** as empresas e nome fantasia), antes de qualquer escrita em disco ou banco:
- trocar por `[REMOVIDO]`: e-mails; sequências com **11 ou mais dígitos**, com ou sem pontuação entre eles (`.` `-` `/` `(` `)` espaço, `+`), ex.: `123.456.789-01`, `(16) 99999-9999`, `12.345.678/0001-95`. Menos de 11 dígitos fica.
- substitui a regra atual de remover CPF só de pessoa natural.
- se depois da troca não sobra letra nem número fora dos marcadores → observação com `ausencia='removido'` (R7); senão grava o texto com o marcador.
- relatório: `remocoes` = {`razao_social`: n, `nome_fantasia`: n} (linhas alteradas). Nunca registrar o conteúdo removido.
- `EXTRACTOR = "cnpj-v2"` (invalida o cache de recortes antigos).
**C. Disco.** Antes de baixar cada arquivo (não os do cache) e antes da carga no banco, `storage.should_pause()`; se verdadeiro: não baixar, run `falhou` com erro `DiscoCheio`, relatório/saída `status='pausado'`, código de saída ≠ 0 na CLI, nada publicado, meses seguintes do intervalo não rodam; nova execução retoma do cache. Para isso o recorte de cada arquivo concluído tem de continuar no `workdir`.
**Progresso.** Uma linha em stderr por arquivo concluído (nome, lidas, mantidas, segundos) e por fase da carga. Sem conteúdo de linhas.

## T2
**Prioridade: vazamento de clusters.** Fixtures que criam cluster Postgres devem parar o servidor e **apagar o diretório** no teardown, inclusive quando initdb/start/migração/teste falha. Não depender de `--basetemp` nem da retenção do pytest. Execução morta à força não roda teardown: na próxima, apagar sobras com o mesmo prefixo cujo servidor **não** esteja rodando (nunca tocar em `C:\ics`). Teste que roda um pytest filho (um caso passa, um falha) e confere que nenhum diretório nem processo ficou.
**Testes do importador:** saneamento (casos: CPF com e sem pontuação, telefone com DDD, e-mail, CNPJ formatado, nome só com CPF → `removido`, número curto preservado, nada do removido aparece em banco/storage/workdir/saída/relatório) com dados **inventados**; pausa de disco (storage falso com `should_pause`) antes do 1º e no meio, e retomada sem baixar de novo.

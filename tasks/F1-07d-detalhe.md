# F1-07d — contrato da preparação do B4 (complementa tasks/F1-07d-backfill.md)
**Donos.** T1: `ics/importers/cnpj.py`. T2: só `tests/test_importer_cnpj.py`, a partir deste contrato, sem ler o código novo do T1. Testes primeiro quando der. Sem commit, sem dependência nova, sem rede da Receita, sem Drive real, sem tocar em banco real, sem ler `rclone.conf`. **Ninguém inicia o backfill.**

## A. Falha de upload não perde nem trava o mês (`--arquivar-originais`)
- Falha **do envio** (rclone não abre, pipe quebrado, saída ≠ 0, tamanho divergente, `moveto` falha) não interrompe o download/filtro e **não causa novo download**: o rclone é morto, o destino temporário apagado, o arquivo fica `pendente` e o mês é publicado.
- Falha **da Receita ou de parse** com envio ligado: como hoje (até 2 novas tentativas), mas a **última tentativa vai sem envio** (envio lento não pode derrubar o download); se ela passar, `pendente`.
- O rclone só é iniciado no primeiro bloco recebido (espera do limite de requisições não abre processo nem chama o remoto).
- Manifesto: cada arquivo baixado ganha `arquivo_cold`: `ok` | `pendente` (sem a opção: chave ausente).
- Marcador de cache: `arquivado` = `true` | `"pendente"` | `false`. Com a opção: `true` e `"pendente"` são aceitos do cache (`pendente` segue pendente); `false` baixa de novo.
- Relatório: `arquivos_pendentes` (nomes) e `erros_envio` (nome → últimos ≤300 caracteres do stderr do rclone, ou o tipo do erro). Falha de envio também em uma linha no stderr.

## B. `--arquivar-pendentes`
- `--env X --arquivar-pendentes` com `--mes` ou `--desde/--ate`; não combina com `--from-recorte` nem `--arquivar-originais`. Não grava nada no banco (nem `ingestion_run`); usa o mesmo advisory lock.
- Por mês: manifesto mais recente de `receita/manifesto/AAAA-MM`; para cada arquivo `pendente`, baixa por `fetch_stream` (url e bytes do manifesto; `FetchDeferred` espera) e envia sem gravar em disco. Só promove o objeto se o sha256 do stream for o do manifesto; se divergir, apaga o temporário e marca `divergente` (a Receita regravou o arquivo).
- Ao fim do mês (também se parar no meio), se algo mudou, grava um manifesto novo no mesmo grupo (mesmo conteúdo, só `arquivo_cold` atualizado).
- **2 falhas de envio seguidas → parar tudo** (não gastar requisições da Receita), `status="pausado"`, saída 1. Mês sem manifesto: pular e listar em `sem_manifesto`.
- Retorno/impressão: `{status, enviados, bytes_enviados, pendentes, divergentes, sem_manifesto, erros_envio}`.
- Sem rotação de conta/chave/remoto; o backoff de rate limit é o do próprio rclone.

## C. Medidas por mês no relatório (caminho com rede)
`bytes_enviados` (só `ok`), `segundos_envio` (tempo de parede dos arquivos enviados com sucesso, do primeiro bloco à promoção), `segundos_bloqueado_envio` (parcela dentro das chamadas ao rclone), `upload_bytes_por_segundo` (= bytes_enviados/segundos_envio, ou null; é a velocidade efetiva, limitada pelo mais lento entre download e envio), `banco_bytes` (`pg_database_size`). `segundos`, `bytes_trafegados`, `hot_bytes` continuam. Arquivo vindo do cache não soma tempo nem bytes enviados.

## Testes mínimos (T2; base remota = pasta local, rclone real ou falso via `RCLONE_BIN`)
envio que falha → mês publicado, nada rebaixado, `pendente` no manifesto e nenhum `.part` · retomada do mês não rebaixa pendente · `--arquivar-pendentes` envia byte a byte e atualiza o manifesto; segunda execução não faz nada · sha divergente → `divergente`, nada promovido · 2 falhas seguidas param sem baixar o resto · `FetchDeferred` não inicia rclone · falha da Receita nas 2 primeiras tentativas → 3ª sem envio e `pendente` · medidas presentes e coerentes.

# F1-05 — Revisão: fetch + storage, streaming, rclone
Gerente Claude, 2026-12-03. Executores: Codex T1 (a), Codex T2 (b).

## F1-05a (`ics/fetch.py`) — **aceito com ressalvas**
Testado: suíte completa 80 passed, 5 skipped. Sonda própria, 100 MB com queda na metade: retomada por `Range` com SHA-256 correto, pico de 0,4 MB; sem `Range`, `FetchRestartRequired` e nenhum hash publicado; evidência pequena gravada pelo `StorageManager` real (raiz temporária); host fora da lista recusado. Hosts, auditoria de reativação e retomada conferidos por leitura. O autor relata 20/20 em `test_fetch.py` (não repeti).

1. Consumidor **deve descartar** o que recebeu em qualquer erro do stream; só `sha256` preenchido indica leitura completa.
2. Streaming exige `Content-Length` (200 em chunked é recusado). Se o servidor da Receita envia: **não verificado**.
3. `StorageManager.put` não guarda URL nem data: a proveniência (ADR-004/009) tem de ser registrada por quem consome (F1-06).
4. `fetch` não consulta `should_pause()`: o orquestrador precisa fazê-lo.
5. Evidência de origem de arquivos grandes e auditoria de reativação ficam em `C:\ics\state\fetch.sqlite3`: precisa entrar no backup (cobertura atual: não verificada).
6. Reativação é manual só por regra: quem tem shell consegue rodar o comando.
7. Detecção de CAPTCHA continua heurística. `common_crawl` permite só `commoncrawl.org`. Todas as fontes seguem desabilitadas.

## F1-05b (`tests/test_storage_rclone.py`) — **código revisado, integração NÃO validada**
`C:\ics\bin\rclone.exe` não existe: 4 testes pulados, nunca executados. Rodar quando a F0-01b instalar; **o COLD não deve ser ligado antes**.

## Atualização 2026-12-03 — F1-05b **validada**
`C:\ics\bin\rclone.exe` (v1.76.0) presente: os 4 testes de `tests/test_storage_rclone.py` **rodaram e passaram** (remoto `crypt` sobre pasta local: roundtrip com cryptcheck e restauração; apagado/corrompido preserva o HOT; conteúdo divergente recusado). **Drive real não testado.**

# F1-02 — Revisão de `ics/storage.py`
Gerente Claude, 2026-12-03. Correções: Bucha Codex T2.

## Rodada 1 — **devolvido (risco de perda de dados)**
`tests/test_storage.py`: 7 passed. `rclone` não está instalado: **`RcloneBackend` nunca foi executado nem testado**.

**Bloqueantes**
- **S1 (leitura do código).** `verify_remote` usa `rclone check`. A ADR-006 exige `cryptcheck`/hash; em remoto `crypt` o `check` comum não tem hash para comparar e pode aprovar só por tamanho (comportamento: **não verificado**, conferir na documentação oficial e citar URL). Como `evict()` apaga o HOT com base nisso: usar `cryptcheck` (ou `check --download`), falhar fechado (qualquer dúvida = não verificado) e testar o argv e o código de saída com `subprocess` falso.
- **S2 (testado).** `get()` devolveu `b'LIXO'` de um cache adulterado. Conferir SHA-256 do objeto em toda leitura (HOT, cache, remoto); cache inválido é apagado e baixado de novo; se persistir, erro. `evict()` só apaga se o objeto está no manifesto/zip do pacote verificado com o mesmo hash.
- **S3 (testado).** Zips de `packs/` nunca são apagados e não entram em `status()` nem em `should_pause()`: o disco guarda tudo duas vezes. Apagar o zip de staging só **depois** de verificado; contar staging e cache no status e no orçamento.
- **S4 (testado).** LRU usa contador que zera a cada processo: após reiniciar, o recém-usado parece o mais antigo. Usar `time.time()`.
- **S5 (testado).** `put` do mesmo conteúdo com `reproducible=False` mantém `True`: dado irreproduzível some do KPI de risco. Qualquer `False` prevalece.

**Necessários para virar Postgres sem reescrever**
- **S6.** `StorageManager` instancia `_Catalog` direto. Aceitar o catálogo por parâmetro, com um `Protocol` dos métodos usados; nenhum SQL fora da classe SQLite; o gerenciador não pode depender de tipos do SQLite. Teste com um catálogo falso em memória.
- **S7.** Conexões SQLite não são fechadas (`with conn` só faz commit). Usar `closing`.

**Menores**
- **S8.** `upload_pending` engole a exceção: devolver o motivo por pacote.
- **S9.** `group` vai cru para caminho remoto: rejeitar `..`, `:`, barra invertida e caminho absoluto. `upload_pending` deve usar o `remote_path` gravado, não recalcular.

**Fica fora desta tarefa (vai ao Maestro):** CLI, `rclone about`, histórico de falhas, concorrência entre processos.

## Rodada 2 — **devolvido (um ponto)**
Testado: 22 passed; S2–S5 confirmados por sonda própria; com o ZIP no COLD apagado ou corrompido após `verified`, `evict()` não apaga o HOT. S1, S6–S9 conferidos por leitura.

- **S10 (testado).** `pack()` sem `ICS_COLD_REMOTE` grava `remote_path` relativo; depois de configurar o remoto, `upload_pending()` recusa para sempre ("Destino COLD inválido") e os objetos não podem ser reempacotados. Sem perda de dados (ficam no HOT), mas nunca ganham cópia. `pack()` deve falhar com erro claro, sem criar nada, quando não há remoto. Um teste.

## Rodada 3 — **aceito com ressalvas**
Testado: 24 passed; `pack()` sem remoto falha antes de gravar.

1. **`rclone` real nunca rodou** (não instalado). O argv de `check --download --match -` só foi testado com `subprocess` falso; fonte lida pelo autor: https://rclone.org/commands/rclone_check/ (não reli). Se o comportamento diferir, a verificação falha fechada. **Antes de ligar o COLD:** teste de integração com `rclone` real em remoto `crypt` sobre pasta local, incluindo restauração.
2. `check --download` e `evict()` baixam o pacote inteiro de novo: mais tráfego e espaço temporário (~256 MB por pacote).
3. Queda no meio de `pack()` ou logo após `verified` pode deixar arquivo órfão em `packs/`, contado no orçamento.
4. Catálogo ainda é SQLite; a troca por Postgres é uma classe nova que cumpre `StorageCatalog`. `local_path` é gravado absoluto.
5. Sem concorrência entre processos, sem CLI, sem `rclone about`.

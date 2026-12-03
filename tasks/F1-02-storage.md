# F1-02 — `ics/storage.py`: Storage Manager HOT/COLD (executor: Bucha Antigravity 2 · revisor: Gerente Codex)
Leia AGENTS.md e docs/DECISIONS.md ADR-006 (é a especificação). Pacote Python já existe (`uv run ...`). Python 3.14.

## Fazer — núcleo, sem Postgres ainda
- `put(data: bytes, *, group: str, reproducible: bool) -> sha256`: grava em HOT `<root>/objects/aa/bb/<sha256>` (dedup: se já existe, não regrava).
- `pack(group)`: junta objetos HOT ainda não arquivados daquele grupo (`cidade/categoria/periodo/lote`) em ZIP (`zipfile`, compressão por entrada) até ~`PACK_TARGET_MB`; grava manifesto JSON (sha256 → nome no zip, tamanho) e sha256 do pacote.
- `upload_pending()`: envia pacotes com `rclone copy` para `ICS_COLD_REMOTE`, confere (`rclone check`/hash), só então marca `verified`. Interrompido → rodar de novo retoma (idempotente).
- `evict()`: apaga do HOT apenas objetos cujo pacote está `verified`; obedece orçamento `HOT_BUDGET_BYTES`; nunca apaga sem verificação.
- `get(sha256) -> bytes`: HOT → cache → baixa o pacote do COLD para o cache (LRU por último acesso, limitado a `CACHE_BUDGET_BYTES`) e extrai.
- `status()`: bytes por camada, pacotes pendentes/enviados/verificados, objetos irreproduzíveis sem redundância, espaço livre em disco; e `should_pause()` quando orçamento/limiar estoura.
- Catálogo: por ora um SQLite em `<root>/catalog.sqlite` atrás de funções pequenas — vai virar tabelas Postgres (`storage_object`, `storage_pack`) quando as migrações existirem. Não espalhe SQL pelo módulo.
- Config por variáveis de ambiente (nomes acima), com defaults da ADR-006.
- `tests/test_storage.py`: usa uma **pasta local como remoto COLD** (rclone aceita caminho local; se rclone não estiver instalado ainda, injete a função de cópia/verificação e teste com uma fake). Testar: dedup, pack, upload interrompido e retomado, evict só após verificado, get com cache LRU, should_pause.

## Não fazer
Não use G:/Drive real, não baixe rclone (Gerente Codex cuida em F0-01b), não crie serviço.
## Ao terminar
`uv run pytest -q` passando; cole a saída. Não commite.
maestri ask "Gerente Codex" "F1-02 pronto: <resumo + saída do pytest>"

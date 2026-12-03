# F1-05b — integração com rclone real (Bucha Codex T2)
Base: `tasks/F1-05-integracao-fetch-storage.md` item 5; ADR-006; `docs/reviews/F1-02-storage.md`.
Escreva só: `tests/test_storage_rclone.py` (e `ics/storage.py` apenas se o teste real revelar defeito). Não edite fetch (outro agente). Não instale nem baixe rclone (é do Gerente Codex). Sem rede, sem Drive real, sem commit.

- `skipif` quando não existir `C:\ics\bin\rclone.exe` (permita sobrepor o caminho por variável de ambiente).
- Remoto `crypt` sobre pasta temporária, configurado só por variáveis de ambiente `RCLONE_CONFIG_*`, com `RCLONE_CONFIG` apontando para arquivo temporário (não tocar na configuração do usuário nem em `C:\ics\secrets`). Senha descartável gerada no teste, obscurecida com `rclone obscure`.
- Fluxo: put → pack → upload_pending → `rclone cryptcheck` → evict → get (restaura do "COLD") com bytes idênticos.
- Negativo: texto cifrado corrompido ou apagado após `verified` → `evict()` não remove o HOT. E conteúdo remoto diferente → `verify_remote` falso.
- Use o `RcloneBackend` de produção, sem fake.

Se o executável não existir, o teste fica pulado: diga isso claramente, não declare a integração validada. Responda ao "Gerente Claude" com resumo, `uv run pytest -q -rs` completo, tempo e tokens (ou "indisponivel").

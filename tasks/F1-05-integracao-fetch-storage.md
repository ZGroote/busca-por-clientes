# F1-05 — Integrar fetch + storage e modo streaming (dono: Gerente Claude; executores: Codex T1/T2)
Base: ressalvas 2, 3 e 5 das revisões F1-01/F1-02. Leia ADR-005, ADR-006, ADR-008.
1. **Streaming:** `fetch_stream(source_id, url) -> context manager` que entrega o corpo em blocos sem carregar em memória (arquivos de GB da Receita), com os mesmos limites/retry/suspensão do `fetch`. Calcula sha256 e bytes durante a leitura. Retomada por `Range` quando o servidor suportar; se não suportar, recomeça (registre qual).
2. **Evidência via StorageManager:** `fetch` pequeno → `StorageManager.put(group=..., reproducible=...)`. Arquivo grande de base pública → **não** guardar inteiro (ADR-006): registrar só URL + sha256 + tamanho + data como evidência de origem; quem consome (importador) guarda o recorte.
3. **Hosts permitidos por fonte** (`allowed_hosts` em sources.toml); redirect para host fora da lista = erro.
4. **Reativação de fonte suspensa:** CLI `python -m ics.fetch reactivate <fonte> --motivo "..."` que registra quem/quando/por quê; nunca automática.
5. **Integração rclone real (condicional):** se existir `C:\ics\bin\rclone.exe` (Gerente Codex está instalando em F0-01b), teste de integração com remoto `crypt` sobre **pasta local temporária**: put → pack → upload → cryptcheck → evict → get (restaura do "COLD"). Se não existir ainda, deixe o teste marcado `skipif` e reporte.
Testes sem rede externa. `uv run pytest -q` completo verde. Não commite. Consolidado ao Maestro.

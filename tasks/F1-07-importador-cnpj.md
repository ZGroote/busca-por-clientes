# F1-07 — Importador CNPJ São Carlos + backfill (dono: Gerente Claude; executores T1/T2)
Leia ADR-005, 006, 008, 009 (rev. 3), 010 e docs/research/cnpj-layout.md, receita-historico.md. Use `ics.fetch.fetch_stream`, `ics.storage`, `ics.temporal` — não reimplemente nada deles.
## Fluxo por mês (ordem crescente de mês, ADR-009 R2)
1. Listar arquivos do mês (WebDAV); gravar **manifesto nacional** (URL, tamanho, sha256 calculado no streaming, Last-Modified) — ADR-010 item 2.
2. **Estabelecimentos** (10 zips) em streaming: manter linha se `MUNICIPIO == '7079'` **ou** CNPJ já conhecido no banco (R8 — saída do território vira mudança de endereço). Conferir nº de colunas = layout esperado; divergiu → parar o mês e registrar.
3. **Empresas** e **Simples**: chaveados por CNPJ básico → filtrar pelo conjunto de básicos obtidos no passo 2.
4. Só campos da ADR-008 (sem sócios, e-mail, telefone). Endereço como atributo composto, CNAEs secundários como conjunto, ausência tipada (R6/R7). `pessoa_natural_relacionada` para natureza jurídica de empresário individual/MEI.
5. Recorte bruto do mês (só linhas mantidas) → `StorageManager.put(group="receita/sao-carlos/AAAA-MM", reproducible=True)`; o arquivo nacional NÃO é guardado aqui (job separado, ADR-010 item 3).
6. Observações via `ics.temporal` (só mudanças; presença = verificação), `snapshot` + `establishment_seen`, lote publicado em transação curta ao final. Reimportar mês = idempotente.
## Execução
- CLI: `uv run python -m ics.importers.cnpj --env dev --mes 2026-11` e `--desde 2023-05 --ate 2026-11`.
- Fonte `receita_cnpj` precisa estar `enabled = true` em `config/sources.toml` com `allowed_hosts` da Receita — habilite **só** essa fonte. Limites da fonte valem.
- Testes com zips sintéticos minúsculos (layout real, dados inventados) — sem rede nos testes.
- **Execução real 1:** só `--env dev --mes 2026-11`. Reporte: linhas lidas/mantidas por arquivo, nº de estabelecimentos de São Carlos, ativos vs. baixados, tempo, bytes trafegados, pico de RAM, espaço HOT usado. Pare aí: backfill dos 43 meses e OPS só depois do meu OK.
- Migrações precisam estar aplicadas no `ics_dev` (Gerente Codex/`migrate.ps1`); se não estiverem, aplique só no dev com o executor dele e avise.
Consolidado ao Maestro.

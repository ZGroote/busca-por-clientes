# F0-09 — Revisão: snapshots históricos da Receita
Gerente Claude, 2026-12-03. Entregável: `docs/research/receita-historico.md`.

## **Aceito com ressalvas**
**Conferido (testado por mim, 2026-12-03):**
- `PROPFIND` em https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/ : 43 pastas, 2023-05 a 2026-11, 294.135.372.513 bytes. Confere.
- Primeiros 64 KB de `Estabelecimentos0`, `Empresas0` e `Simples` (HTTP 206, em memória, só contagem), 2023-05 e 2026-11: **30, 7 e 7 colunas nos dois**. Isso cobre o que o relatório deixou como não verificado, apenas quanto ao número de colunas nas linhas lidas; significado e domínios de cada coluna não foram comparados, nem meses intermediários.
- Nomes das entradas trazem o que **provavelmente** é a data de extração (`D30513` = 2023-05-13; `D61114` = 2026-11-14): candidato a `valido_em` (ADR-009). Interpretação minha, sem documento da Receita.

**Ressalvas**
1. **`cnpj.tar.gz` "consolidado antigo, não usar" não tem evidência: desconsiderar.** Li os primeiros 256 KB: começa por `2025-05/` (datas internas 2025-05-12). O restante (64 GB) é **não verificado**.
2. "Layout atual introduzido em nov/2020 (lido)" está sem link: **não verificado**.
3. 267–268 GB sem `Socios` é extrapolação de dois meses, não medida.
4. `getlastmodified` mostra pastas antigas regravadas em 2025 e 2026: o conteúdo pode não ser o publicado originalmente (não verificado).
5. Não há compromisso conhecido de a Receita manter meses antigos (não verificado). Se o histórico importa, o recorte de São Carlos deve ser extraído cedo.
6. Volume do recorte de São Carlos: não verificado; medir no primeiro mês importado.

Não reli: Base dos Dados, portal legado (404) e o teste de `Municipios`/`Cnaes`.

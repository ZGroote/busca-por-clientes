# F0-09 — Snapshots Históricos da Receita Federal (CNPJ)

- **Data de acesso / verificação:** 2026-12-03
- **Contexto:** ADR-009 (modelo temporal append-only) e ADR-008 (minimização LGPD — não importar `Socios`).
- **Escopo:** Apenas listagem WebDAV (`PROPFIND`) e leitura em streaming de 3 linhas de `Municipios.zip` e `Cnaes.zip` do mês mais antigo (`2023-05/`). Nenhum arquivo grande foi baixado.

---

## 1. Pastas mensais disponíveis no WebDAV oficial da Receita (`testado`)

- **Fonte:** `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/` (acesso em 2026-12-03 via `PROPFIND Depth: 1`, `HTTP 207 Multi-Status`).
- **Mês mais antigo:** `2023-05`
- **Mês mais recente:** `2026-11`
- **Total de snapshots mensais:** **43 meses**
- **Lacunas entre `2023-05` e `2026-11`:** **nenhuma (0 lacunas)** — série mensal contínua.
- **Outro item na raiz:** `cnpj.tar.gz` (`63.954.782.749 bytes`, `Wed, 28 Jan 2026 15:22:29 GMT` — consolidado antigo, não usar).
- **Soma exata dos 43 meses (`quota-used-bytes` do índice WebDAV):** **`294.135.372.513 bytes`** (**294,14 GB** / **273,93 GiB**).
  - *Validação do campo `quota-used-bytes`:* em `2023-05/` (`6.007.594.638 bytes`) e `2026-11/` (`7.870.490.248 bytes`), `quota-used-bytes` bateu exatamente com a soma de `getcontentlength` dos 37 `.zip` internos (`testado`).

### Série mensal completa (`testado` em 2026-12-03)

| Mês | Tamanho total (bytes) | GB (base 10) | `getlastmodified` (WebDAV) |
|---|---:|---:|---|
| `2023-05` | 6.007.594.638 | 6,008 | Tue, 20 May 2025 20:54:47 GMT |
| `2023-06` | 6.044.184.076 | 6,044 | Tue, 20 May 2025 20:54:47 GMT |
| `2023-07` | 6.082.209.154 | 6,082 | Tue, 20 May 2025 20:54:47 GMT |
| `2023-08` | 6.435.825.045 | 6,436 | Tue, 20 May 2025 20:54:47 GMT |
| `2023-09` | 6.165.324.523 | 6,165 | Tue, 20 May 2025 20:54:47 GMT |
| `2023-10` | 6.209.533.278 | 6,210 | Tue, 20 May 2025 20:54:46 GMT |
| `2023-11` | 6.251.064.745 | 6,251 | Tue, 20 May 2025 20:54:46 GMT |
| `2023-12` | 6.237.642.655 | 6,238 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-01` | 6.193.943.607 | 6,194 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-02` | 6.234.506.391 | 6,235 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-03` | 6.272.458.104 | 6,272 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-04` | 6.319.338.142 | 6,319 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-05` | 6.358.663.253 | 6,359 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-06` | 6.394.491.454 | 6,394 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-07` | 6.442.424.509 | 6,442 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-08` | 6.489.526.693 | 6,490 | Tue, 20 May 2025 20:54:45 GMT |
| `2024-09` | 6.560.974.792 | 6,561 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-10` | 6.723.175.781 | 6,723 | Tue, 20 May 2025 20:54:46 GMT |
| `2024-11` | 6.642.688.629 | 6,643 | Tue, 20 May 2025 20:54:47 GMT |
| `2024-12` | 6.686.575.152 | 6,687 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-01` | 6.720.755.207 | 6,721 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-02` | 6.778.096.264 | 6,778 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-03` | 6.846.528.116 | 6,847 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-04` | 6.871.620.854 | 6,872 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-05` | 6.920.339.339 | 6,920 | Tue, 20 May 2025 20:54:47 GMT |
| `2025-06` | 6.975.373.279 | 6,975 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-07` | 7.016.231.772 | 7,016 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-08` | 7.060.493.699 | 7,060 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-09` | 7.116.587.930 | 7,117 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-10` | 7.161.113.161 | 7,161 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-11` | 7.204.973.916 | 7,205 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2025-12` | 7.257.677.193 | 7,258 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-01` | 7.293.581.228 | 7,294 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-02` | 7.368.700.767 | 7,369 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-03` | 7.424.287.301 | 7,424 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-04` | 7.476.893.973 | 7,477 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-05` | 7.526.218.735 | 7,526 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-06` | 7.590.152.252 | 7,590 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-07` | 7.643.363.104 | 7,643 | Sun, 02 Aug 2026 09:06:42 GMT |
| `2026-08` | 7.692.070.350 | 7,692 | Sun, 09 Aug 2026 18:35:31 GMT |
| `2026-09` | 7.758.926.262 | 7,759 | Mon, 14 Sep 2026 15:08:06 GMT |
| `2026-10` | 7.808.752.942 | 7,809 | Tue, 13 Oct 2026 22:09:31 GMT |
| `2026-11` | 7.870.490.248 | 7,870 | Mon, 16 Nov 2026 10:10:13 GMT |
| **Total (43 meses)** | **294.135.372.513** | **294,135** | — |

---

## 2. Snapshots anteriores a `2023-05` (fontes oficiais e espelhos)

| Fonte | URL | Data | Disponibilidade pré-`2023-05` | Gratuito sem conta paga? | Licença | Status |
|---|---|---|---|---|---|---|
| **WebDAV oficial RFB** | `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/` | 2026-12-03 | **Não** — inicia em `2023-05` | Sim (público, sem conta) | Decreto nº 8.777/2016 (licença específica no `dados.gov.br`: `não verificado`) | `testado` |
| **Portal legado RFB** | `https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/` | 2026-12-03 | **Não** (`HTTP 404 Not Found`) | — | — | `testado` |
| **Base dos Dados (`br_me_cnpj`)** | `https://basedosdados.org/` | 2026-12-03 | Mantém fotografias históricas tratadas no BigQuery (`lido`); data exata do snapshot mais antigo disponível gratuitamente: **`não verificado`** | Parcial: BigQuery oferece 1 TB/mês gratuito, mas exige conta Google Cloud; atualizações recentes exigem plano pago (*BD Pro*) (`lido`) | `não verificado` (não inspecionamos a página da licença do dataset diretamente) | `lido` / `não verificado` |
| **Repositórios comunitários (GitHub)** | Ex.: `github.com` | 2026-12-03 | Backups informais de terceiros de 2020–2022 (`lido`), sem garantia de integridade/proveniência oficial | Variável | `não verificado` | `lido` |

**Conclusão prática:** Para backfill 100% oficial, gratuito, sem conta e com proveniência direta (ADR-004), o horizonte confirmado hoje é **`2023-05` a `2026-11` (43 meses contínuos)**.

---

## 3. Estabilidade do layout ao longo do tempo (`2023-05` vs `2026-11`)

- **Estrutura de arquivos (`testado` via `PROPFIND Depth: 1` em `2023-05/`):** exatamente **37 arquivos `.zip`** com os mesmos nomes de `2026-11/` (`Estabelecimentos0..9.zip`, `Empresas0..9.zip`, `Socios0..9.zip`, `Simples.zip`, `Municipios.zip`, `Cnaes.zip`, `Paises.zip`, `Naturezas.zip`, `Motivos.zip`, `Qualificacoes.zip`).
- **Amostra em streaming de `2023-05/` (`testado`, 8 KB lidos por arquivo, sem salvar `.zip`):**
  - `2023-05/Municipios.zip` (`F.K03200$Z.D30513.MUNICCSV`): 2 colunas, sem cabeçalho, separador `;`, aspas duplas `"`, `ISO-8859-1` — `L1: ['0001', 'GUAJARA-MIRIM']`. **Idêntico a `2026-11/`.**
  - `2023-05/Cnaes.zip` (`F.K03200$Z.D30513.CNAECSV`): 2 colunas, sem cabeçalho, separador `;`, aspas duplas `"`, `ISO-8859-1` — `L1: ['0111301', 'Cultivo de arroz']`. **Idêntico a `2026-11/`.**
- **Ressalvas:**
  - Colunas internas de `Estabelecimentos`, `Empresas` e `Simples` em `2023-05/` não foram amostradas nesta tarefa (regra de usar apenas `Municipios`/`Cnaes`): eventuais diferenças internas nesses 3 grupos ficam **`não verificado`** (o layout atual da RFB foi introduzido em nov/2020, `lido`).
  - A partir de **julho/2026**, entrou em produção o **CNPJ alfanumérico** (`cnpj-alfanumerico.pdf`, ver `docs/research/cnpj-layout.md`): o parser deve modelar `CNPJ_BASICO` e `CNPJ_ORDEM` como texto em todos os meses.

---

## 4. Estimativa de custo de backfill para São Carlos-SP

### 4.1 Bytes a trafegar em streaming (compactados)
- **Todos os 43 meses (pasta completa, incluindo `Socios`):** **`294,14 GB`** (`294.135.372.513 bytes` — `testado`, média de **6,84 GB/mês**).
- **Excluindo `Socios0..9.zip` (conforme ADR-008):**
  - Em `2023-05/` (`testado`): `5.453.290.795 bytes` (**5,45 GB**, 90,77% do mês; `Socios` = 554,3 MB).
  - Em `2026-11/` (`testado`, cruzando com `docs/research/cnpj-receita.md`): `7.171.494.504 bytes` (**7,17 GB**, 91,12% do mês; `Socios` = 699,0 MB).
  - Aplicando a proporção observada (~91%) sobre os 43 meses: **~267–268 GB** de tráfego total em streaming (média **~6,22 GB/mês**).
- **Alternativa de menor tráfego (amostragem temporal):** se o operador optar por backfill trimestral (ex.: 15 meses) ou semestral (ex.: 8 meses) em vez de mensal, o tráfego cai proporcionalmente (~93 GB ou ~50 GB sem `Socios`).

### 4.2 Volume armazenado (recorte só de São Carlos-SP — HOT e COLD)
- **Status:** **`não verificado`**. Não há contagem primária com fonte do total de estabelecimentos (ativos + baixados) de São Carlos-SP; o tamanho exato do recorte por mês (e do delta append-only da ADR-009) será medido diretamente na primeira ingestão em streaming.

# Proposta de fonte `[sources.cno]` — CNO da Receita Federal

Data: **2026-12-04**. Referências: `docs/research/cno-metadados.md`, `docs/reviews/K-09-cno-metadados.md` (complemento 2026-12-04) e `ics/fetch.py` (teto por host da K-14).  
> **Nota:** `config/sources.toml` **não foi editado** nesta tarefa. O bloco abaixo é apenas proposta e permanece desabilitado (`enabled = false`) até aprovação do Maestro.

---

## 1. Bloco proposto para `config/sources.toml`

- **Fonte oficial localizada (`docs/reviews/K-09-cno-metadados.md`):**
  - Conjunto no dados.gov.br: https://dados.gov.br/dados/conjuntos-dados/cadastro-nacional-de-obras-cno (licença **Creative Commons Attribution**).
  - Compartilhamento de dados: `https://arquivos.receitafederal.gov.br/index.php/s/PC6732BXG9B98W3` (WebDAV `public.php/dav/files/PC6732BXG9B98W3/`).
  - Pacote verificado via `PROPFIND`: **um arquivo ZIP de 342.141.635 bytes (~326 MiB)**, ETag `d102308b29d31140f4e07caf9b9afa0f`.

```toml
# Cadastro Nacional de Obras (CNO) — Receita Federal (Dados Abertos, CC-BY).
# Compartilha o host arquivos.receitafederal.gov.br com receita_cnpj sob o teto
# conjunto [hosts."arquivos.receitafederal.gov.br"] (K-14).
[sources.cno]
enabled = false
allowed_hosts = ["arquivos.receitafederal.gov.br"]
rpm = 1
rph = 2
rpd = 4
min_interval_s = 60
timeout_s = 120
max_retries = 1
max_wait_s = 300
user_agent = "ICS/0.0.1"
```

---

## 2. Divisão do teto por host com `receita_cnpj`

O executor (`ics/fetch.py`, K-14) **já suporta teto conjunto por host** via bloco `[hosts."arquivos.receitafederal.gov.br"]`. Com isso:
- `[sources.cno]` e `[sources.receita_cnpj]` passam a competir pelo mesmo orçamento de host (evitando soma indevida de requisições ao servidor da Receita).
- Os valores conservadores propostos acima (`rpm = 1`, `rph = 2`, `rpd = 4`, `min_interval_s = 60`) cobrem listagem `PROPFIND` + download do ZIP único sem pressionar o teto diário do host compartilhado.

---

## 3. Viabilidade de "streaming, nunca mais de 1 GB parado"

- **Confirmado viável para o arquivo compactado:** o pacote oficial é **um ZIP de 342.141.635 bytes (~326 MiB)**, bem abaixo do limite de 1 GB em disco.
- **Fluxo recomendado:**
  1. Baixar o ZIP por `fetch_stream("cno", url)` para um arquivo temporário (~326 MiB).
  2. Ler cada CSV interno diretamente do ZIP via `zipfile.ZipFile.open(member)` em streaming (sem extrair os CSVs descompactados para o disco), alimentando `ics.construtoras.cno.parse_cno_stream(...)` em uma passada por arquivo.
  3. Descartar imediatamente na leitura qualquer linha sem CNPJ válido (com validação de DV), mantendo em memória apenas os CNOs selecionados, e apagar o ZIP temporário assim que a leitura terminar.
- **Ainda a verificar no arquivo real:** tamanho descompactado, nomes literais dos cabeçalhos, codificação e se o NI vem com zeros à esquerda (o parser registra `stats["ni_comprimentos"]` sem expor valores).

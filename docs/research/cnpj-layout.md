# F0-08 — Conferência do Layout Oficial dos Dados Abertos do CNPJ (Receita Federal)

- **Data de acesso / verificação:** 2026-12-03
- **Competência dos dados amostrados:** `2026-11/` (WebDAV oficial `arquivos.receitafederal.gov.br`)
- **Status:** **`testado`** — PDF oficial de layout (`cnpj-metadados.pdf`), PDF oficial do CNPJ alfanumérico (`cnpj-alfanumerico.pdf`) e amostra real de 5 linhas em streaming (`Estabelecimentos0.zip`, `Empresas0.zip`, `Simples.zip`, `Municipios.zip`, `Cnaes.zip`, sem salvar `.zip` em disco; dados pessoais mascarados) conferidos diretamente.

---

## 1. Documentos oficiais baixados e validados (`testado`)

| Documento | URL oficial | Data | Método / Status | Tamanho | SHA-256 | Observações |
|---|---|---|---|---:|---|---|
| **Layout Dados Abertos CNPJ** (`cnpj-metadados.pdf`) | `https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf` | 2026-12-03 | GET (`curl.exe -sSL`, sem alterar User-Agent) → **200** (`%PDF-`) | 59.315 bytes | `0a52d6bdfb61a07425e352a0e692932306a5ec9ecad682f5f9e28059e1a5fce0` | 6 páginas; texto extraído via `pdftotext -layout`. Nota: `HEAD` (`curl -I`) retorna `403 Forbidden`, mas `GET` simples retorna `200`. |
| **Perguntas e Respostas — CNPJ Alfanumérico** (`cnpj-alfanumerico.pdf`) | `https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf` | 2026-12-03 | GET (`curl.exe -sSL`, sem alterar User-Agent) → **200** (`%PDF-`) | 801.190 bytes | `c59ab587536ca22f634373cd6a0603afc834f286d3f557e60ad488f4e6264835` | Texto extraído via `pdftotext -layout`. Nota: `HEAD` (`curl -I`) retorna `403 Forbidden`, mas `GET` simples retorna `200`. |

### Nota sobre o CNPJ alfanumérico (`cnpj-alfanumerico.pdf`, `testado`)
- **Estrutura (14 posições):** `AA.AAA.AAA/AAAA-DV`
  - **12 primeiras posições** (`CNPJ_BASICO` de 8 posições + `CNPJ_ORDEM` de 4 posições): alfanuméricas, aceitando dígitos `0–9` e letras maiúsculas `A–Z`.
  - **2 últimas posições (`DV`):** numéricas, calculadas pelo algoritmo módulo 11 convertendo os caracteres pelo código ASCII.
- **Vigência e coexistência:** início em produção a partir de **julho de 2026**; CNPJs numéricos existentes continuam válidos e coexistem com os alfanuméricos.
- **Implicação para o parser:** `CNPJ_BASICO` e `CNPJ_ORDEM` **devem ser tratados como texto (`TEXT`)**, nunca como inteiro.

---

## 2. Parâmetros gerais de formato (PDF vs. amostra real)

> **Limitação do PDF oficial:** `cnpj-metadados.pdf` lista **nome do campo e descrição** (incluindo códigos de domínio), mas **não especifica tipo de dado nem tamanho máximo**, nem encoding, aspas ou formato de data. Portanto, **tipo, tamanho, encoding, aspas e formato de data são `observados na amostra`**.

| Parâmetro | O que diz `cnpj-metadados.pdf` | Observado na amostra (5 tabelas, `2026-11/`) | Status |
|---|---|---|---|
| **Separador** | Ponto e vírgula (`;`) — item 1, pág. 5 ("padrão de carga automática em Bancos de Dados Relacionais") | `;` em todas as 5 tabelas | `conferido` |
| **Cabeçalho** | Não especificado no PDF | Ausente (1ª linha já é dado) | `observado na amostra` |
| **Aspas** | Não especificado no PDF | `"` (aspas duplas em todos os campos; `quoted=True`) | `observado na amostra` |
| **Encoding** | Não especificado no PDF | `ISO-8859-1` (`latin-1`; confirmado por `não`, `algodão` em `Cnaes.zip`) | `observado na amostra` |
| **Formato de data** | Não especificado no PDF | `YYYYMMDD` (8 dígitos); vazio `""` em `Estabelecimentos` ou sentinela `"00000000"` em `Simples` | `observado na amostra` |
| **Decimal (`CAPITAL_SOCIAL`)** | Não especificado no PDF | Vírgula `,` (ex.: `5000,00`, `0,00`, `30000,00`) | `observado na amostra` |

---

## 3. Divergências identificadas entre PDF e amostra/regra vigente

1. **`SITUAÇÃO CADASTRAL` (`Estabelecimentos`, col. 6):** o PDF lista os códigos misturando 1 e 2 dígitos (`01 - NULA`, `2 - ATIVA`, `3 - SUSPENSA`, `4 - INAPTA`, `08 - BAIXADA`), enquanto a amostra real traz **sempre 2 dígitos com zero à esquerda** (`02`, `04`, `08`). O parser deve normalizar/comparar com 2 dígitos (`"02"` para Ativa).
2. **`CNPJ BÁSICO` e `CNPJ ORDEM` (`Estabelecimentos` cols. 1–2; `Empresas` col. 1; `Simples` col. 1):** o PDF ainda descreve esses campos como *"oito primeiros dígitos do CNPJ"* e *"do nono até o décimo segundo dígito do CNPJ"*, **não cobrindo o CNPJ alfanumérico** (vigente desde julho/2026 conforme `cnpj-alfanumerico.pdf`).

---

## 4. Tabelas e colunas

> **Critério de status:** `conferido` = nome e posição batem entre `cnpj-metadados.pdf` e a amostra real; `divergente` = divergência entre o texto do PDF e a amostra real ou regra vigente do CNPJ alfanumérico. Tipo e tamanho são sempre **`observado na amostra`** (o PDF não os declara).

### 4.1 Estabelecimentos (`Estabelecimentos0.zip` → `K3241.K03200Y0.D61114.ESTABELE` — 30 colunas)

| # | Nome no PDF | Códigos / domínios no PDF | Tipo e tamanho (`observado na amostra`) | Status |
|---:|---|---|---|---|
| 1 | `CNPJ BÁSICO` | "Número base de inscrição no CNPJ (oito primeiros dígitos do CNPJ)" | texto, 8 chars (`[CNPJ_BASICO_1]`, ...) | `divergente` *(PDF não cobre CNPJ alfanumérico; posição bate)* |
| 2 | `CNPJ ORDEM` | "Número do estabelecimento (do nono até o décimo segundo dígito)" | texto, 4 chars (`0001`) | `divergente` *(PDF não cobre CNPJ alfanumérico; posição bate)* |
| 3 | `CNPJ DV` | "Dígito verificador (dois últimos dígitos do CNPJ)" | texto numérico, 2 chars (`09`, `55`, `35`, `21`, `56`) | `conferido` |
| 4 | `IDENTIFICADOR MATRIZ/FILIAL` | `1 - MATRIZ`, `2 - FILIAL` | texto/código, 1 char (`1`) | `conferido` |
| 5 | `NOME FANTASIA` | Nome fantasia | texto, variável (vazio em L1–L4; preenchido em L5, mascarado) | `conferido` |
| 6 | `SITUAÇÃO CADASTRAL` | `01 - NULA`, `2 - ATIVA`, `3 - SUSPENSA`, `4 - INAPTA`, `08 - BAIXADA` | texto/código, 2 chars (`08`, `02`, `04`) | `divergente` *(PDF usa `2`,`3`,`4`; amostra usa `02`,`04`)* |
| 7 | `DATA SITUAÇÃO CADASTRAL` | Data do evento da situação cadastral | data `YYYYMMDD`, 8 chars (`20240728`, `20230418`, `20260617`) | `conferido` |
| 8 | `MOTIVO SITUAÇÃO CADASTRAL` | Código do motivo da situação cadastral | texto/código, 2 chars (`01`, `00`, `63`) | `conferido` |
| 9 | `NOME DA CIDADE NO EXTERIOR` | Nome da cidade no exterior | texto (vazio `""` em L1–L5) | `conferido` |
| 10 | `PAIS` | Código do país | texto/código, 3 chars (`""` em L1–L4; `105` em L5) | `conferido` |
| 11 | `DATA DE INÍCIO ATIVIDADE` | Data de início da atividade | data `YYYYMMDD`, 8 chars (`20230418`) | `conferido` |
| 12 | `CNAE FISCAL PRINCIPAL` | Código da atividade econômica principal | texto/código, 7 chars (`5620104`, `7020400`, ...) | `conferido` |
| 13 | `CNAE FISCAL SECUNDÁRIA` | Códigos das atividades secundárias; item 5 (pág. 6): separados por vírgula | texto, lista separada por `,` (`4729601,4729699,4772500` em L3) | `conferido` |
| 14 | `TIPO DE LOGRADOURO` | Descrição do tipo de logradouro | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 15 | `LOGRADOURO` | Nome do logradouro | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 16 | `NÚMERO` | Número do estabelecimento; quando vazio, haverá `S/N` | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 17 | `COMPLEMENTO` | Complemento do endereço | texto, variável (preenchido em L1,L3,L5, mascarado) | `conferido` |
| 18 | `BAIRRO` | Bairro | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 19 | `CEP` | Código de Endereçamento Postal | texto, 8 chars (preenchido em L1–L5, mascarado) | `conferido` |
| 20 | `UF` | Sigla da Unidade da Federação | texto, 2 chars (`CE`, `RJ`, `MT`, `BA`, `SP`) | `conferido` |
| 21 | `MUNICÍPIO` | Código do município de jurisdição (TOM) | texto/código, 4 chars (`1389`, `5877`, `9151`, `3849`, `7107`) | `conferido` |
| 22 | `DDD 1` | Contém o DDD 1 | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 23 | `TELEFONE 1` | Contém o número do telefone 1 | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 24 | `DDD 2` | Contém o DDD 2 | texto, variável (preenchido em L5, mascarado) | `conferido` |
| 25 | `TELEFONE 2` | Contém o número do telefone 2 | texto, variável (preenchido em L5, mascarado) | `conferido` |
| 26 | `DDD DO FAX` | Contém o DDD do fax | texto (vazio `""` em L1–L5) | `conferido` |
| 27 | `FAX` | Contém o número do fax | texto (vazio `""` em L1–L5) | `conferido` |
| 28 | `CORREIO ELETRÔNICO` | Contém o e-mail do contribuinte | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 29 | `SITUAÇÃO ESPECIAL` | Situação especial da empresa | texto (vazio `""` em L1–L5) | `conferido` |
| 30 | `DATA DA SITUAÇÃO ESPECIAL` | Data em que entrou em situação especial | data `YYYYMMDD` (vazio `""` em L1–L5) | `conferido` |

### 4.2 Empresas (`Empresas0.zip` → `K3241.K03200Y0.D61114.EMPRECSV` — 7 colunas)

| # | Nome no PDF | Códigos / domínios no PDF | Tipo e tamanho (`observado na amostra`) | Status |
|---:|---|---|---|---|
| 1 | `CNPJ BÁSICO` | "Número base de inscrição no CNPJ (oito primeiros dígitos do CNPJ)" | texto, 8 chars (`[CNPJ_BASICO_E1]`..`[CNPJ_BASICO_E5]`) | `divergente` *(PDF não cobre CNPJ alfanumérico; posição bate)* |
| 2 | `RAZÃO SOCIAL / NOME EMPRESARIAL` | Nome empresarial da pessoa jurídica | texto, variável (preenchido em L1–L5, mascarado) | `conferido` |
| 3 | `NATUREZA JURÍDICA` | Código da natureza jurídica | texto/código, 4 chars (`2135`, `4014`) | `conferido` |
| 4 | `QUALIFICAÇÃO DO RESPONSÁVEL` | Qualificação da PF responsável pela empresa | texto/código, 2 chars (`50`, `34`) | `conferido` |
| 5 | `CAPITAL SOCIAL DA EMPRESA` | Capital social da empresa | decimal com `,` (`5000,00`, `0,00`, `30000,00`) | `conferido` |
| 6 | `PORTE DA EMPRESA` | `00 - NÃO INFORMADO`, `01 - MICRO EMPRESA`, `03 - EMPRESA DE PEQUENO PORTE`, `05 - DEMAIS` | texto/código, 2 chars (`01`, `05`) | `conferido` |
| 7 | `ENTE FEDERATIVO RESPONSÁVEL` | Preenchido para grupo de Natureza Jurídica `1XXX`/`1XX` (ex.: `UNIÃO`, `SÃO PAULO - SP`); demais em branco | texto (vazio `""` em L1–L5) | `conferido` |

### 4.3 Simples (`Simples.zip` → `F.K03200$W.SIMPLES.CSV.D61114` — 7 colunas)

| # | Nome no PDF | Códigos / domínios no PDF | Tipo e tamanho (`observado na amostra`) | Status |
|---:|---|---|---|---|
| 1 | `CNPJ BÁSICO` | "Número base de inscrição no CNPJ (oito primeiros dígitos do CNPJ)" | texto, 8 chars (`00000000`..`00000013`) | `divergente` *(PDF não cobre CNPJ alfanumérico; posição bate)* |
| 2 | `OPÇÃO PELO SIMPLES` | `S - SIM`, `N - NÃO`, `EM BRANCO - OUTROS` | texto, 1 char (`N`, `S`) | `conferido` |
| 3 | `DATA DE OPÇÃO PELO SIMPLES` | Data de opção pelo Simples | data `YYYYMMDD`, 8 chars (`20070701`, `20180101`, ...) | `conferido` |
| 4 | `DATA DE EXCLUSÃO DO SIMPLES` | Data de exclusão do Simples | data `YYYYMMDD` ou `00000000`, 8 chars | `conferido` |
| 5 | `OPÇÃO PELO MEI` | `S - SIM`, `N - NÃO`, `EM BRANCO - OUTROS` | texto, 1 char (`N`) | `conferido` |
| 6 | `DATA DE OPÇÃO PELO MEI` | Data de opção pelo MEI | data `YYYYMMDD` ou `00000000`, 8 chars | `conferido` |
| 7 | `DATA DE EXCLUSÃO DO MEI` | Data de exclusão do MEI | data `YYYYMMDD` ou `00000000`, 8 chars | `conferido` |

### 4.4 Municípios (`Municipios.zip` → `F.K03200$Z.D61114.MUNICCSV` — 2 colunas)

| # | Nome no PDF | Códigos / domínios no PDF | Tipo e tamanho (`observado na amostra`) | Status |
|---:|---|---|---|---|
| 1 | `CÓDIGO` | Código do município | texto/código, 4 chars (`0001`..`0005`) | `conferido` |
| 2 | `DESCRIÇÃO` | Nome do município | texto, variável (`GUAJARA-MIRIM`, `PORTO VELHO`, ...) | `conferido` |

### 4.5 CNAEs (`Cnaes.zip` → `F.K03200$Z.D61114.CNAECSV` — 2 colunas)

| # | Nome no PDF | Códigos / domínios no PDF | Tipo e tamanho (`observado na amostra`) | Status |
|---:|---|---|---|---|
| 1 | `CÓDIGO` | Código da atividade econômica | texto/código, 7 chars (`0111301`..`0112101`) | `conferido` |
| 2 | `DESCRIÇÃO` | Nome da atividade econômica | texto, variável (`Cultivo de arroz`, `Cultivo de algodão herbáceo`, ...) | `conferido` |

---

## 5. Amostra real em streaming (5 linhas de `Estabelecimentos0.zip`, mascarada)

- **URL:** `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/2026-11/Estabelecimentos0.zip`
- **Data de leitura:** 2026-12-03 (`testado` via streaming HTTP + `zlib.decompressobj(-15)` em memória; **16.464 bytes** lidos do stream, zip não salvo em disco)
- **Arquivo interno:** `K3241.K03200Y0.D61114.ESTABELE`
- **Mascaramento aplicado:** `NOME_FANTASIA`, endereço (`TIPO_LOGRADOURO`, `LOGRADOURO`, `NUMERO`, `COMPLEMENTO`, `BAIRRO`, `CEP`), telefones/fax (`DDD_1`, `TELEFONE_1`, `DDD_2`, `TELEFONE_2`, `DDD_FAX`, `FAX`) e `CORREIO_ELETRONICO`.

```text
L1 (cols=30, quoted=True): ['[CNPJ_BASICO_1]', '0001', '[DV]', '1', '', '08', '20240728', '01', '', '', '20230418', '5620104', '', '[MASCARADO_TIPO_LOG]', '[MASCARADO_LOGRADOURO]', '[MASCARADO_NUM]', '[MASCARADO_COMPL]', '[MASCARADO_BAIRRO]', '[MASCARADO_CEP]', 'CE', '1389', '[MASCARADO_DDD1]', '[MASCARADO_TEL1]', '', '', '', '', '[MASCARADO_EMAIL]', '', '']
L2 (cols=30, quoted=True): ['[CNPJ_BASICO_2]', '0001', '[DV]', '1', '', '02', '20230418', '00', '', '', '20230418', '7020400', '', '[MASCARADO_TIPO_LOG]', '[MASCARADO_LOGRADOURO]', '[MASCARADO_NUM]', '', '[MASCARADO_BAIRRO]', '[MASCARADO_CEP]', 'RJ', '5877', '[MASCARADO_DDD1]', '[MASCARADO_TEL1]', '', '', '', '', '[MASCARADO_EMAIL]', '', '']
L3 (cols=30, quoted=True): ['[CNPJ_BASICO_3]', '0001', '[DV]', '1', '', '02', '20230418', '00', '', '', '20230418', '4723700', '4729601,4729699,4772500', '[MASCARADO_TIPO_LOG]', '[MASCARADO_LOGRADOURO]', '[MASCARADO_NUM]', '[MASCARADO_COMPL]', '[MASCARADO_BAIRRO]', '[MASCARADO_CEP]', 'MT', '9151', '[MASCARADO_DDD1]', '[MASCARADO_TEL1]', '', '', '', '', '[MASCARADO_EMAIL]', '', '']
L4 (cols=30, quoted=True): ['[CNPJ_BASICO_4]', '0001', '[DV]', '1', '', '04', '20260617', '63', '', '', '20230418', '4399103', '', '[MASCARADO_TIPO_LOG]', '[MASCARADO_LOGRADOURO]', '[MASCARADO_NUM]', '', '[MASCARADO_BAIRRO]', '[MASCARADO_CEP]', 'BA', '3849', '[MASCARADO_DDD1]', '[MASCARADO_TEL1]', '', '', '', '', '[MASCARADO_EMAIL]', '', '']
L5 (cols=30, quoted=True): ['[CNPJ_BASICO_5]', '0001', '[DV]', '1', '[MASCARADO_NOME_FANTASIA]', '02', '20230418', '00', '', '105', '20230418', '8599604', '', '[MASCARADO_TIPO_LOG]', '[MASCARADO_LOGRADOURO]', '[MASCARADO_NUM]', '[MASCARADO_COMPL]', '[MASCARADO_BAIRRO]', '[MASCARADO_CEP]', 'SP', '7107', '[MASCARADO_DDD1]', '[MASCARADO_TEL1]', '[MASCARADO_DDD2]', '[MASCARADO_TEL2]', '', '', '[MASCARADO_EMAIL]', '', '']
```

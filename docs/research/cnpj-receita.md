# F0-02 — Pesquisa: Dados Abertos do CNPJ (Receita Federal) — Foco em São Carlos-SP

- **Data de acesso / verificação:** 2026-12-03
- **Escopo:** Pesquisa apenas (sem código de coleta). Todos os itens abaixo distinguem explicitamente o que foi **testado/aberto** diretamente do que foi **lido em documentação/fontes secundárias**.

---

## 1. URL oficial atual, frequência de atualização e licença

### URL oficial atual (testado em 2026-12-03)
- **URL legada (NÃO funciona mais):** `https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/`
  - **Testado:** `curl -sL -I` em 2026-12-03 retornou **`HTTP/1.1 404 Not Found`** (servidor Nextcloud).
- **URL oficial atual (Nextcloud / WebDAV público):**
  - Endpoint WebDAV (listagem e download direto): `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/`
  - Interface web correspondente: `https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9`
  - **Testado:** `PROPFIND Depth: 1` no endpoint WebDAV em 2026-12-03 retornou **`HTTP/1.1 200 OK`**, listando pastas mensais de `2023-05/` até `2026-11/`, além de um arquivo consolidado `cnpj.tar.gz` (~63,95 GB, de 28/01/2026 — não usar).
- **Catálogo oficial (lido):** Portal Brasileiro de Dados Abertos (`https://dados.gov.br`, conjunto *"Cadastro Nacional da Pessoa Jurídica - CNPJ"*) e página da RFB no `gov.br` (`https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/cadastros/consultas/dados-publicos-cnpj`).

### Frequência de atualização
- **Testado (via datas das pastas no WebDAV em 2026-12-03):** **Mensal**, geralmente publicada entre os dias 9 e 16 de cada mês:
  - `2026-08/` — `09 Aug 2026`
  - `2026-09/` — `14 Sep 2026`
  - `2026-10/` — `13 Oct 2026`
  - `2026-11/` — `16 Nov 2026` (competência mais recente em 2026-12-03)

### Licença
- **Lido** (portal `gov.br` / Receita Federal / Decreto nº 8.777/2016 — Política de Dados Abertos do Poder Executivo Federal):
  - O conteúdo dos portais da Receita Federal no `gov.br` declara licença padrão **Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada (CC BY-ND 3.0)**, salvo indicação em contrário no conjunto de dados.
  - O uso interno para cruzamento, ETL e análise de dados abertos públicos é amparado pela política de dados abertos (Decreto nº 8.777/2016), exigindo **atribuição da fonte** (Receita Federal do Brasil) e respeito à LGPD (seção 5).
  - *Nota:* A licença específica exibida na página do dataset em `dados.gov.br` não foi aberta diretamente nesta pesquisa (**não verificado** no HTML do `dados.gov.br`).

---

## 2. Lista de arquivos e tamanhos (competência `2026-11/`)

**Testado** via `PROPFIND Depth: 1` em `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/2026-11/` em 2026-12-03.
Total da pasta `2026-11/`: **37 arquivos `.zip`**, somando **7.870.490.248 bytes (~7,33 GiB / 7,87 GB compactados)**.

| Grupo | Arquivos | Tamanho compactado (bytes) | Tamanho aprox. |
|---|---|---:|---:|
| **Estabelecimentos** | `Estabelecimentos0.zip` | 2.321.438.760 | **2,32 GB** |
| | `Estabelecimentos1.zip` a `Estabelecimentos9.zip` (9 arquivos, 336–369 MB cada) | 3.139.779.108 | ~3,14 GB |
| **Empresas** | `Empresas0.zip` | 580.989.288 | 581 MB |
| | `Empresas1.zip` a `Empresas9.zip` (9 arquivos, 78–99 MB cada) | 815.442.236 | ~815 MB |
| **Sócios** | `Socios0.zip` | 255.704.600 | 256 MB |
| | `Socios1.zip` a `Socios9.zip` (9 arquivos, 49,0–49,6 MB cada) | 443.291.144 | ~443 MB |
| **Simples / MEI** | `Simples.zip` | 313.773.702 | 314 MB |
| **Tabelas auxiliares** | `Municipios.zip` | 43.443 | 43 KB |
| | `Cnaes.zip` | 22.078 | 22 KB |
| | `Paises.zip` | 2.745 | 2,7 KB |
| | `Naturezas.zip` | 1.585 | 1,6 KB |
| | `Motivos.zip` | 1.180 | 1,2 KB |
| | `Qualificacoes.zip` | 980 | 1,0 KB |

> **Atenção ao disco C: (~20 GB livres, regra #9 de `AGENTS.md`):** `Estabelecimentos0.zip` sozinho tem **2,32 GB** compactado (ultrapassa o limite de 1 GB sem streaming). Não deve ser baixado integralmente para o disco antes de filtrar.

---

## 3. Layout dos arquivos (colunas)

**Lido** da documentação de layout da Receita Federal (`Layout_dos_Dados_Abertos_CNPJ.pdf` / `cnpj-metadados.pdf` via `gov.br` e projetos de referência; *não baixamos os `.zip` grandes para inspecionar o cabeçalho, mas `Municipios.zip` foi aberto e confirmou CSV sem cabeçalho, separador `;`, aspas duplas `"` e codificação `ISO-8859-1`*).

### Características técnicas gerais
- **Formato:** CSV separado por ponto e vírgula (`;`), campos delimitados por aspas duplas (`"`), **sem linha de cabeçalho**.
- **Codificação:** `ISO-8859-1` (Latin-1) — confirmado ao abrir `Municipios.zip` em 2026-12-03.
- **Chave de junção:** `CNPJ_BASICO` (8 primeiros dígitos, preservar zeros à esquerda como texto).

### 3.1 Estabelecimentos (`Estabelecimentos0..9.zip` — 30 colunas)
1. `CNPJ_BASICO` (8 dígitos)
2. `CNPJ_ORDEM` (4 dígitos: `0001` = matriz, `0002+` = filial)
3. `CNPJ_DV` (2 dígitos verificadores)
4. `IDENTIFICADOR_MATRIZ_FILIAL` (`1` = Matriz, `2` = Filial)
5. `NOME_FANTASIA`
6. `SITUACAO_CADASTRAL` (`01` Nula, `02` Ativa, `03` Suspensa, `04` Inapta, `08` Baixada)
7. `DATA_SITUACAO_CADASTRAL` (`YYYYMMDD`)
8. `MOTIVO_SITUACAO_CADASTRAL` (FK → `Motivos`)
9. `NOME_CIDADE_EXTERIOR`
10. `PAIS` (FK → `Paises`)
11. `DATA_INICIO_ATIVIDADE` (`YYYYMMDD`)
12. `CNAE_FISCAL_PRINCIPAL` (7 dígitos, FK → `Cnaes`)
13. `CNAE_FISCAL_SECUNDARIA` (códigos de 7 dígitos separados por vírgula)
14. `TIPO_LOGRADOURO`
15. `LOGRADOURO`
16. `NUMERO`
17. `COMPLEMENTO`
18. `BAIRRO`
19. `CEP` (8 dígitos, preservar zero à esquerda)
20. `UF` (2 letras, ex.: `SP`)
21. `MUNICIPIO` (**código TOM da Receita**, 4 dígitos — FK → `Municipios`)
22. `DDD_1`
23. `TELEFONE_1`
24. `DDD_2`
25. `TELEFONE_2`
26. `DDD_FAX`
27. `FAX`
28. `CORREIO_ELETRONICO`
29. `SITUACAO_ESPECIAL`
30. `DATA_SITUACAO_ESPECIAL` (`YYYYMMDD`)

### 3.2 Empresas (`Empresas0..9.zip` — 7 colunas)
1. `CNPJ_BASICO` (8 dígitos — chave para cruzar com Estabelecimentos)
2. `RAZAO_SOCIAL` (Nome empresarial)
3. `NATUREZA_JURIDICA` (4 dígitos — FK → `Naturezas`)
4. `QUALIFICACAO_RESPONSAVEL` (FK → `Qualificacoes`)
5. `CAPITAL_SOCIAL` (valor numérico com vírgula decimal)
6. `PORTE_EMPRESA` (`00` Não informado, `01` Microempresa, `03` Empresa de Pequeno Porte, `05` Demais)
7. `ENTE_FEDERATIVO_RESPONSAVEL` (preenchido apenas para natureza jurídica `1XX`)

### 3.3 Tabelas auxiliares
- **Municípios (`Municipios.zip` — testado em 2026-12-03):** 2 colunas: `CODIGO_TOM` ; `NOME_MUNICIPIO` (maiúsculas, sem acento).
- **CNAEs (`Cnaes.zip` — lido):** 2 colunas: `CODIGO_CNAE` (7 dígitos) ; `DESCRICAO`.
- **Demais auxiliares (`Naturezas`, `Motivos`, `Paises`, `Qualificacoes` — lido):** 2 colunas cada (`CODIGO` ; `DESCRICAO`).

---

## 4. Código de São Carlos-SP na tabela de Municípios da Receita

**Testado** em 2026-12-03 baixando `Municipios.zip` (43.443 bytes) diretamente de `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/2026-11/Municipios.zip` e filtrando por `SAO CARLOS`:

```csv
"7079";"SAO CARLOS"
"7867";"SAO CARLOS DO IVAI"
"8315";"SAO CARLOS"
```

- **Código TOM (Receita Federal) de São Carlos-SP:** **`7079`** (diferente do código IBGE `3548906`).
- **Armadilha identificada:** existe outra cidade chamada `SAO CARLOS` na tabela (`8315`, correspondente a São Carlos-SC).
- **Regra obrigatória de filtro em `Estabelecimentos`:** filtrar simultaneamente por **`UF == "SP"` E `MUNICIPIO == "7079"`** (coluna 20 e coluna 21, 1-indexed).

---

## 5. Proposta de filtragem em streaming e estimativa de volume

### Como filtrar São Carlos sem descompactar no disco
Para respeitar o limite de espaço em `C:` (~20 GB livres, regra #9: não gravar arquivos > 1 GB sem streaming e exclusão imediata):

1. **Estabelecimentos (`Estabelecimentos0..9.zip`) — HTTP streaming direto (zero arquivo `.zip` em disco):**
   - Fazer requisição HTTP em streaming (`requests.get(url, stream=True)` ou `httpx.stream`) alimentando um descompressor ZIP em streaming (ex.: biblioteca Python **`stream-unzip`**) que lê os bytes do `.zip` em chunks na memória sem precisar gravar os 2,32 GB de `Estabelecimentos0.zip` no disco.
   - Decodificar linha a linha (`ISO-8859-1`), fazer `csv.reader(..., delimiter=';')`, manter **apenas** linhas onde `row[19] == 'SP'` e `row[20] == '7079'` (e opcionalmente `row[5] == '02'` se quisermos só ativas, ou manter todas com flag de situação).
   - Gravar o resultado filtrado diretamente em SQLite/Parquet/CSV local (poucos MB) e guardar em memória o `set` de `CNPJ_BASICO` encontrados em São Carlos (~40k–130k strings de 8 bytes ≈ < 10 MB de RAM).
2. **Empresas (`Empresas0..9.zip`) e Simples (`Simples.zip`) — segundo passo filtrado pelo `set` de `CNPJ_BASICO`:**
   - Mesmo padrão de streaming HTTP + `stream-unzip` (nenhum desses arquivos passa de 581 MB, mas o streaming mantém o uso de disco próximo de zero).
   - Manter apenas linhas cujo `row[0]` (`CNPJ_BASICO`) esteja no `set` coletado de São Carlos.
3. **Tabelas auxiliares (`Municipios`, `Cnaes`, `Naturezas`, `Motivos`, `Qualificacoes`):**
   - Total < 100 KB; podem ser lidas diretamente em memória.
4. **Sócios (`Socios0..9.zip`):**
   - Avaliar se é realmente necessário coletar (ver seção 6 — LGPD). Se não for necessário para o MVP, **não baixar**.

### Estimativa de volume de linhas para São Carlos-SP
- **Lido** (levantamentos baseados em dados da Receita Federal / Sebrae / ACISC, acesso em 2026-12-03 — ex.: [Portal da Cidade São Carlos](https://portaldacidade.com), [Sebrae](https://sebrae.com.br)):
  - **Estabelecimentos ativos (`SITUACAO_CADASTRAL == "02"`):** estimativa entre **37.000 e 44.000** CNPJs ativos em São Carlos-SP (~86% micro e pequenos negócios, incluindo MEIs).
  - **Total histórico (ativas + baixadas + inaptas + suspensas):** não há número oficial publicado para o recorte completo; tipicamente na base da RFB o total histórico é ~2x a 3x o número de ativas, ou seja, **~80.000 a 130.000 linhas** em `Estabelecimentos` (estimativa — **não verificado** nos arquivos brutos).
  - **Tamanho em disco após filtro:** ~15 a 40 MB em CSV/SQLite para todas as linhas de São Carlos (trivial para o disco C:).

---

## 6. Campos com dado pessoal e implicações da LGPD (Lei nº 13.709/2018)

**Lido** (LGPD — Lei nº 13.709/2018; orientações da ANPD e documentação da RFB, acesso em 2026-12-03):

### Campos com dado pessoal presentes na base aberta
1. **Tabela `Socios`:**
   - `NOME_SOCIO` (nome civil completo de pessoa física).
   - `CNPJ_CPF_SOCIO` (**CPF mascarado** no formato `***XXXXXX**`, ocultando os 3 primeiros e os 2 últimos dígitos). *Atenção:* dado mascarado/pseudonimizado ainda é **dado pessoal** sob a LGPD quando combinável com nome completo e empresa para identificar a pessoa natural.
   - `FAIXA_ETARIA` e `REPRESENTANTE_LEGAL`.
2. **Tabela `Empresas` (casos de MEI e Empresário Individual — EI):**
   - `RAZAO_SOCIAL` frequentemente contém o **nome civil completo** do titular (e em cadastros antigos de MEI, até dígitos do CPF).
3. **Tabela `Estabelecimentos` (casos de MEI e EI):**
   - `TELEFONE_1`, `TELEFONE_2`, `CORREIO_ELETRONICO`: em MEIs e EIs, costumam ser o **celular e e-mail pessoais** do cidadão.
   - `LOGRADOURO`, `NUMERO`, `COMPLEMENTO`, `BAIRRO`, `CEP`: em MEIs que trabalham em casa, correspondem ao **endereço residencial**.

### O que a LGPD implica para guardar esses dados no projeto
- **MEI e EI são pessoas naturais:** A LGPD protege pessoas naturais (Art. 1º). Embora o dado venha de base pública da Receita Federal, o **Art. 7º, § 3º** exige que o tratamento posterior de dados pessoais de acesso público respeite a **finalidade, a boa-fé e o interesse público** que justificaram sua disponibilização, e o **Art. 7º, § 4º** (dados tornados manifestamente públicos) não dispensa os princípios gerais (finalidade, adequação, necessidade/minimização e segurança — Art. 6º).
- **Recomendações práticas para o projeto (alinhadas às regras #4 e #5 de `AGENTS.md`):**
  1. **Minimização na ingestão:** **não ingerir `Socios0..9.zip`** no MVP (evita guardar nomes civis, faixas etárias e CPFs mascarados sem necessidade comercial direta).
  2. **Tratamento de contato de MEI/EI:** marcar registros de MEI/EI (via `NATUREZA_JURIDICA == "2135"` e tabela `Simples`) e **não armazenar ou isolar/mascarar** `TELEFONE` e `CORREIO_ELETRONICO` quando não forem estritamente necessários para a análise territorial (lembrando que o projeto **proíbe contatar empresas**).
  3. **Segurança e uso estritamente local:** manter o banco local fora do git (`.gitignore`), sem redistribuição pública dos dados brutos de pessoas físicas/MEIs.

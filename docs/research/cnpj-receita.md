# F0-02 — Pesquisa: Dados Abertos do CNPJ (Receita Federal) — Foco em São Carlos-SP

- **Data de acesso / verificação:** 2026-12-03
- **Escopo:** Pesquisa apenas (sem código de coleta). Todos os itens distinguem explicitamente o que foi **testado** diretamente (com saída real) do que foi **lido** (com URL específica) ou **não verificado**.

---

## 1. URL oficial atual, frequência de atualização e licença

### URL oficial atual (testado em 2026-12-03)
- **URL legada (NÃO funciona mais):** `https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/`
  - **Testado:** `curl.exe -sL -I` em 2026-12-03 retornou **`HTTP/1.1 404 Not Found`**.
- **URL oficial atual (Nextcloud / WebDAV público):**
  - Endpoint WebDAV (listagem e download direto): `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/`
  - Interface web correspondente: `https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9`
  - **Testado:** `curl.exe -s -i -X PROPFIND -H "Depth: 0" "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/"` em 2026-12-03 retornou **`HTTP/1.1 207 Multi-Status`**:
    ```http
    HTTP/1.1 207 Multi-Status
    Date: Thu, 03 Dec 2026 06:34:13 GMT
    DAV: 1, 3, extended-mkcol, nextcloud-checksum-update
    ```
  - `PROPFIND Depth: 1` listou pastas mensais de `2023-05/` até `2026-11/`, além de um arquivo consolidado `cnpj.tar.gz` (63.954.782.749 bytes, de 28/01/2026 — não usar).

### Frequência de atualização
- **Testado (via `getlastmodified` das pastas no WebDAV em 2026-12-03):** **Mensal**, publicada entre os dias 9 e 16 de cada mês:
  - `2026-08/` — `Sun, 09 Aug 2026 18:35:31 GMT`
  - `2026-09/` — `Mon, 14 Sep 2026 15:08:06 GMT`
  - `2026-10/` — `Tue, 13 Oct 2026 22:09:31 GMT`
  - `2026-11/` — `Mon, 16 Nov 2026 10:10:13 GMT` (competência mais recente em 2026-12-03)

### Licença e base legal de uso
- **Licença específica do conjunto de dados no `dados.gov.br`:** **não verificado** (o rodapé institucional do portal `gov.br` menciona *CC BY-ND 3.0*, que restringe obras derivadas, mas refere-se ao site institucional e não foi confirmada como licença específica do dataset de CNPJ).
- **Base legal de livre utilização:** Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo Federal, [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm)). **Texto literal do Art. 4º: `não verificado`** (o acesso direto via `curl` ao Planalto deu timeout e à Câmara dos Deputados não retornou o artigo nesta sessão).

---

## 2. Lista de arquivos e tamanhos (competência `2026-11/`)

**Testado** via `PROPFIND Depth: 1` em `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/2026-11/` em 2026-12-03.
Total da pasta `2026-11/`: **37 arquivos `.zip`**, somando **7.870.490.248 bytes (~7,33 GiB / 7,87 GB compactados)**.

| Grupo | Arquivos | Tamanho compactado (bytes) | Tamanho aprox. |
|---|---|---:|---:|
| **Estabelecimentos** | `Estabelecimentos0.zip` | 2.321.438.760 | **2,32 GB** |
| | `Estabelecimentos1.zip` a `Estabelecimentos9.zip` (9 arquivos, 336–369 MB cada) | 3.139.779.107 | ~3,14 GB |
| **Empresas** | `Empresas0.zip` | 580.989.288 | 581 MB |
| | `Empresas1.zip` a `Empresas9.zip` (9 arquivos, 78–99 MB cada) | 815.441.636 | ~815 MB |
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

- **Status da verificação do PDF oficial de layout:** **não verificado** diretamente (não abrimos o PDF oficial `layout-dados-abertos-cnpj.pdf` / `cnpj-metadados.pdf` nesta sessão; as colunas abaixo foram **lidas** em resumos técnicos de referência sobre o layout da RFB e devem ser conferidas contra o PDF oficial antes de codificar o parser).
- **Formato confirmado ao abrir `Municipios.zip` (testado em 2026-12-03):** CSV sem linha de cabeçalho, separador `;`, campos entre aspas duplas `"`, codificação `ISO-8859-1`.
- **CNPJ Alfanumérico (vigente desde 31/07/2026):** os campos de CNPJ (`CNPJ_BASICO` e `CNPJ_ORDEM`) devem ser modelados como **texto que aceita letras e dígitos** (nunca como inteiro/somente dígitos). Tentativa de abrir o documento oficial [cnpj-alfanumerico.pdf](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf) em 2026-12-03 retornou **`HTTP/1.1 403 Forbidden`** (testado via `curl -sL -I`); portanto, detalhes exatos do formato/cálculo de DV no PDF ficam registrados como **`não verificado`**.

### 3.1 Estabelecimentos (`Estabelecimentos0..9.zip` — 30 colunas, *não verificado no PDF oficial*)
1. `CNPJ_BASICO` (8 caracteres alfanuméricos, texto) · 2. `CNPJ_ORDEM` (4 caracteres alfanuméricos, texto) · 3. `CNPJ_DV` (2 caracteres, texto) · 4. `IDENTIFICADOR_MATRIZ_FILIAL` (`1` Matriz, `2` Filial) · 5. `NOME_FANTASIA` · 6. `SITUACAO_CADASTRAL` (`01` Nula, `02` Ativa, `03` Suspensa, `04` Inapta, `08` Baixada) · 7. `DATA_SITUACAO_CADASTRAL` (`YYYYMMDD`) · 8. `MOTIVO_SITUACAO_CADASTRAL` · 9. `NOME_CIDADE_EXTERIOR` · 10. `PAIS` · 11. `DATA_INICIO_ATIVIDADE` (`YYYYMMDD`) · 12. `CNAE_FISCAL_PRINCIPAL` (7 dígitos) · 13. `CNAE_FISCAL_SECUNDARIA` (separados por vírgula) · 14. `TIPO_LOGRADOURO` · 15. `LOGRADOURO` · 16. `NUMERO` · 17. `COMPLEMENTO` · 18. `BAIRRO` · 19. `CEP` (8 dígitos) · 20. `UF` · 21. `MUNICIPIO` (código TOM da Receita, 4 dígitos) · 22. `DDD_1` · 23. `TELEFONE_1` · 24. `DDD_2` · 25. `TELEFONE_2` · 26. `DDD_FAX` · 27. `FAX` · 28. `CORREIO_ELETRONICO` · 29. `SITUACAO_ESPECIAL` · 30. `DATA_SITUACAO_ESPECIAL`.

### 3.2 Empresas (`Empresas0..9.zip` — 7 colunas, *não verificado no PDF oficial*)
1. `CNPJ_BASICO` · 2. `RAZAO_SOCIAL` · 3. `NATUREZA_JURIDICA` · 4. `QUALIFICACAO_RESPONSAVEL` · 5. `CAPITAL_SOCIAL` · 6. `PORTE_EMPRESA` · 7. `ENTE_FEDERATIVO_RESPONSAVEL`.

### 3.3 Tabelas auxiliares
- **Municípios (`Municipios.zip` — testado em 2026-12-03):** 2 colunas (`CODIGO_TOM` ; `NOME_MUNICIPIO`, sem coluna de UF).
- **CNAEs (`Cnaes.zip`) e demais auxiliares (`Naturezas`, `Motivos`, `Paises`, `Qualificacoes`):** 2 colunas (`CODIGO` ; `DESCRICAO`) — *não verificado diretamente nos arquivos*.

---

## 4. Código de São Carlos-SP na tabela de Municípios da Receita

1. **Testado em `Municipios.zip` (2026-12-03):** baixado de `https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/2026-11/Municipios.zip` (43.443 bytes). Saída real para `SAO CARLOS`:
   ```csv
   "7079";"SAO CARLOS"
   "7867";"SAO CARLOS DO IVAI"
   "8315";"SAO CARLOS"
   ```
   Como `Municipios.zip` **não possui coluna de UF**, ele sozinho não prova qual código pertence a SP.
2. **Confirmado na tabela oficial TOM × IBGE da Receita Federal (testado em 2026-12-03):** `curl.exe -sL "https://www.gov.br/receitafederal/dados/municipios.csv"` retornou:
   ```csv
   7079;3548906;SÃO CARLOS;São Carlos;SP
   8315;4216008;SÃO CARLOS;São Carlos;SC
   ```
- **Conclusão confirmada:** o código TOM de **São Carlos-SP** é **`7079`** (IBGE `3548906`), enquanto `8315` é **São Carlos-SC** (IBGE `4216008`).
- **Regra obrigatória de filtro em `Estabelecimentos`:** filtrar simultaneamente por **`UF == "SP"` E `MUNICIPIO == "7079"`**.

---

## 5. Proposta de filtragem em streaming e estimativa de volume

### Como filtrar São Carlos sem descompactar no disco
Para respeitar o limite de espaço em `C:` (~20 GB livres, regra #9: não gravar arquivos > 1 GB sem streaming e exclusão imediata):

1. **Estabelecimentos (`Estabelecimentos0..9.zip`) — HTTP streaming direto:**
   - Abrir conexão HTTP em streaming (`requests.get(url, stream=True)` ou `httpx.stream`) alimentando um descompressor ZIP em streaming (ex.: biblioteca Python **`stream-unzip`**) que processa os chunks em memória sem gravar `Estabelecimentos0.zip` (2,32 GB) no disco.
   - Decodificar linha a linha (`ISO-8859-1`), fazer `csv.reader(..., delimiter=';')`, manter **apenas** linhas com `UF == "SP"` e `MUNICIPIO == "7079"`.
   - Gravar o resultado filtrado diretamente no banco local (PostgreSQL/CSV filtrado) e manter em memória o conjunto (`set`) de `CNPJ_BASICO` encontrados em São Carlos.
2. **Empresas (`Empresas0..9.zip`) e Simples (`Simples.zip`) — segundo passo filtrado pelo `set` de `CNPJ_BASICO`:**
   - Mesmo padrão de streaming HTTP + `stream-unzip`, mantendo apenas linhas cujo `CNPJ_BASICO` pertença ao conjunto filtrado de São Carlos.
3. **Tabelas auxiliares (`Municipios`, `Cnaes`, `Naturezas`, `Motivos`, `Qualificacoes`):**
   - Total < 100 KB; podem ser lidas diretamente em memória.
4. **Sócios (`Socios0..9.zip`):**
   - Não baixar no MVP por minimização LGPD (ver seção 6).

### Estimativa de volume de linhas para São Carlos-SP
- **Status:** **`não verificado`**. Não localizamos fonte primária aberta com contagem verificável de estabelecimentos (ativos ou históricos) especificamente para São Carlos-SP nesta rodada; o número exato será medido diretamente na primeira execução do script de ingestão em streaming.

---

## 6. Campos com dado pessoal e implicações da LGPD (Lei nº 13.709/2018)

**Lido** (LGPD — Lei nº 13.709/2018, [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm), acesso em 2026-12-03):

### Campos com dado pessoal presentes na base aberta
1. **Tabela `Socios`:** `NOME_SOCIO`, `CNPJ_CPF_SOCIO` (CPF mascarado — ainda é dado pessoal quando combinável para identificar pessoa natural), `FAIXA_ETARIA` e `REPRESENTANTE_LEGAL`.
2. **Tabela `Empresas` (MEI e Empresário Individual):** `RAZAO_SOCIAL` frequentemente contém o nome civil do titular.
3. **Tabela `Estabelecimentos` (MEI e Empresário Individual):** `TELEFONE_1`, `TELEFONE_2`, `CORREIO_ELETRONICO` (frequentemente celular/e-mail pessoais) e endereço (frequentemente residencial).

### Identificação correta de MEI vs. Empresário Individual
- `NATUREZA_JURIDICA == "2135"` identifica **Empresário (Individual)** em geral, **não identifica MEI sozinho**.
- A condição de **MEI** deve ser obtida cruzando `CNPJ_BASICO` com a tabela **`Simples`** (`Simples.zip`), verificando o campo indicador de opção pelo MEI (`OPCAO_PELO_MEI == "S"`).

### Implicações práticas da LGPD para armazenamento local
- MEIs e Empresários Individuais são pessoas naturais protegidas pela LGPD (Art. 1º).
- Mesmo sendo base de acesso público, o **Art. 7º, § 3º** exige que o tratamento posterior respeite finalidade, boa-fé e interesse público, e o **Art. 6º** impõe necessidade/minimização e segurança.
- **Recomendações:**
  1. **Não ingerir `Socios0..9.zip`** no MVP.
  2. **Minimização em MEI/EI:** sinalizar MEI via `Simples.zip` e evitar armazenar/expor `TELEFONE` e `CORREIO_ELETRONICO` de MEI/EI (o projeto proíbe contatar empresas — regra #5).
  3. **Armazenamento estritamente local**, fora do git, sem redistribuição pública.

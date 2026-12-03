# Malhas Territoriais IBGE — Censo Demográfico 2022 (São Carlos / SP)

Data de acesso: **2026-12-03**  
Município-alvo: **São Carlos-SP** — código IBGE **`3548906`** (código Receita Federal/TOM: `7079`).

> **Nota de verificação (lido × testado):** As URLs e os metadados de `SP_bairros_CD2022.gpkg` foram **testados** pelo Gerente Claude em 2026-12-03 (listagem oficial `HEAD` e download temporário de `SP_bairros_CD2022.gpkg`). `SP_setores_CD2022.gpkg` teve URL e tamanho (170M) confirmados na listagem oficial, sem download neste ambiente.

---

## 1. Arquivos oficiais do IBGE (Censo 2022)

Diretório raiz oficial (lido em 2026-12-03):
- https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/

| Conjunto | Arquivo | URL oficial | Formato | Tamanho aprox. | Status |
|---|---|---|---|---|---|
| Setores censitários (SP) | `SP_setores_CD2022.gpkg` | https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/gpkg/UF/SP/SP_setores_CD2022.gpkg | GeoPackage (`.gpkg` / SQLite 3) | 170M (testado via listagem/HEAD) | `confirmado` |
| Bairros (SP) | `SP_bairros_CD2022.gpkg` | https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/bairros/gpkg/UF/SP/SP_bairros_CD2022.gpkg | GeoPackage (`.gpkg` / SQLite 3) | 8,5M / 8.884.224 bytes (testado) | `confirmado` |

- **Host:** `geoftp.ibge.gov.br`
- **Sistema de Referência de Coordenadas (SRC) de origem:** SIRGAS 2000 (`EPSG:4674`). Na carga para o PostGIS (`territorio_setor` e `territorio_bairro`), as geometrias devem ser transformadas para `EPSG:4326` via `ST_Transform(..., 4326)` para alinhar ao atributo `geo` da F1-08.
- **Formato GeoPackage sem dependência nova:** Como `.gpkg` é um banco SQLite 3 padrão (OGC GeoPackage), o recorte do município `3548906` pode ser feito em Python puro com `sqlite3`, filtrando `WHERE CD_MUN = '3548906'` e decodificando o cabeçalho binário GeoPackage (GP) para extrair o WKB puro e passar ao PostGIS (`ST_GeomFromWKB` + `ST_Transform` + `ST_Multi`). O arquivo estadual temporário é apagado imediatamente após o recorte, guardando apenas o recorte municipal no `StorageManager` (`ibge/malhas/2022/3548906`).

### Colunas esperadas (lido)
- **`SP_setores_CD2022.gpkg`**: `CD_SETOR` (código do setor censitário), `CD_MUN` (código do município, 7 dígitos, ex. `3548906`), `NM_MUN`, `CD_DIST`, `NM_DIST`, `CD_SUBDIST`, `NM_SUBDIST`, `CD_BAIRRO` (pode ser nulo), `NM_BAIRRO` (pode ser nulo), `AREA_KM2`, coluna de geometria (`geom`).
- **`SP_bairros_CD2022.gpkg`**: `CD_BAIRRO`, `NM_BAIRRO`, `CD_MUN`, `NM_MUN`, `AREA_KM2`, coluna de geometria (`geom`).

---

## 2. Licença e termos de uso

- **Fonte:** IBGE (Instituto Brasileiro de Geografia e Estatística) — repositório público `geoftp.ibge.gov.br` (acessado via busca em 2026-12-03).
- **Licença:** Dados públicos oficiais de uso aberto com atribuição ao IBGE. Entretanto, **não foi localizado** um arquivo de licença formal específica (ex.: CC-BY) dentro do diretório FTP das malhas — portanto, o texto formal de licença permanece registrado como **`não verificado`** (mesmo critério adotado na F0-07 e na F1-08).
- **Atribuição recomendada:** `"IBGE, Malha de Setores Censitários e Divisões Intramunicipais — Censo Demográfico 2022"`.

---

## 3. São Carlos (`3548906`) possui bairros oficiais na malha do Censo 2022?

- **Estado:** **`confirmado` — NÃO possui (0 polígonos)**.
- **Evidência (testado em 2026-12-03 pelo Gerente Claude):** Inspeção direta de `SP_bairros_CD2022.gpkg` (8.884.224 bytes, baixado em pasta temporária): 2.235 polígonos distribuídos em 58 municípios de SP, SRC `EPSG:4674`, coluna `CD_MUN` presente; filtro `CD_MUN = '3548906'` retorna **0 registros**.
- **Impacto no pipeline (`ics/geo/territorio.py`):**
  - Com 0 polígonos em `territorio_bairro` para `3548906`, a exportação aprovada pelo Maestro (Emenda 1) usa polígonos de **setor censitário** (`setores.geojson` e `dados.js`) com `bairro_declarado` (mais frequente do CNPJ no setor), `bairro_rotulo = "declarado no CNPJ"` e `bairro_estado = "provavel"`. Estabelecimentos sem ponto entram apenas em `bairro_segmento.csv`.
- **Pendência registrada (sem coletar):** Verificar se a Prefeitura de São Carlos publica malha oficial de bairros como dado aberto (apenas localizar a fonte oficial e registrar a licença; sem coletar).

---

## 4. Bloco proposto para `config/sources.toml` (não editado)

Conforme contrato (`tasks/F1-10-detalhe.md`), `config/sources.toml` **não foi alterado**. Segue o bloco pronto para inserção pelo gerente após revisão:

```toml
# IBGE Malhas Territoriais (Setores Censitários e Bairros - Censo 2022).
# https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/
# Licença formal específica: não verificado (dados públicos abertos com atribuição ao IBGE).
[sources.ibge_geo]
enabled = false
allowed_hosts = ["geoftp.ibge.gov.br"]
rpm = 1
rph = 6
rpd = 24
min_interval_s = 60
timeout_s = 120
max_retries = 1
max_wait_s = 300
user_agent = "ICS/0.0.1"
```

---

## 5. Proposta de regra determinística para Região Comercial (somente documentação)

Conforme §5 do brief e `tasks/F1-10-mapear-territorio.md`, a implementação de **Região Comercial** fica para depois do piloto. Proposta determinística e auditável:

1. **Unidade base:** Setores censitários (`territorio_setor`) de São Carlos com área conhecida (`ST_Area(geom::geography) / 1e6` em km²).
2. **Elegibilidade de estabelecimentos:** Estabelecimentos ativos (`situacao_cadastral = '02'`) com atribuição `nivel = 'ponto_setor'` e pertencentes aos segmentos-alvo da F1-09 (excluindo `nao_classificado` ou configurável por lista de segmentos).
3. **Critério de setor comercial (limiar determinístico):** Um setor é classificado como *núcleo comercial* se satisfizer simultaneamente:
   - Contagem mínima absoluta: `N_setor >= 15` estabelecimentos elegíveis; e
   - Densidade mínima: `N_setor / area_km2 >= percentil_75` das densidades dos setores com `N_setor > 0` (ou limiar fixo versionado em configuração, ex. `>= 100 estab/km²`).
4. **Formação de regiões (agrupamento espacial determinístico):**
   - Construir o grafo de adjacência entre setores *núcleo comercial* usando `ST_Touches(a.geom, b.geom)` ou `ST_Intersects(a.geom, b.geom)`.
   - Cada componente conexo do grafo forma uma **Região Comercial** (`ST_Union` dos polígonos dos setores do componente).
5. **Identificação estável e versionada:**
   - `regiao_id`: menor `cd_setor` do componente (garante determinismo).
   - `nome_sugerido`: bairro oficial predominante (se houver) ou nome normalizado mais frequente do campo `endereco.bairro` do CNPJ entre os estabelecimentos do componente, acrescido do sufixo do `regiao_id` em caso de empate.
   - Registrar versão da regra (`regiao_comercial_v1`) e `fonte_sha256` da malha utilizada.

# Fontes públicas de construção e empresas nos EUA

**Acesso às páginas:** 2026-12-04. **Estados na ordem solicitada:** FL, TX, CA, NY. **Modo:** lido = páginas/metadados oficiais consultados; testado = consulta ou download executado. Não fiz consultas de registros, chamadas de API, downloads de arquivos ou buscas com dados de empresas; portanto, nesta pesquisa tudo é **lido**, nada é testado. Tamanho de arquivos e comportamento de coleta automatizada não publicados ficam como **não verificados**.

## Limite da pesquisa e regra de interpretação

A tarefa cita ADR-013 item 8.5; no texto atual de [docs/DECISIONS.md](../DECISIONS.md), a decisão está enumerada como item 8, etapa 5: “EUA, com modelo próprio (alvarás mostram proprietário, requerente ou empreiteiro, não necessariamente o developer)”. Assim, uma licença identifica somente o papel que o campo declara. “Owner”, “applicant”, “contractor”, “permittee”, “sponsor” e “developer” não são intercambiáveis.

As páginas abaixo são fontes municipais/estaduais/federais concretas, não cobertura completa de cada estado. Ausência de base localizada significa apenas que não foi localizada nas páginas oficiais examinadas. Os portais disponibilizam registros públicos, mas isso por si só não autoriza coleta automatizada nem reutilização irrestrita. Não houve cadastro, contato, CAPTCHA ou aceite de termos para baixar dados.

## Base federal comum aos quatro estados: Census Building Permits Survey

[Building Permits Survey (BPS)](https://www.census.gov/construction/bps/index.html) publica estatísticas de novas construções residenciais privadas por EUA, estado, CBSA, condado e lugar; disponibiliza tabelas mensais, acumuladas no ano e anuais. Para FL, TX, CA e NY, usar a linha agregada estadual do mesmo conjunto, não quatro bases locais. O resumo atual está em Excel; os arquivos detalhados geográficos são texto ASCII delimitado por vírgulas. O Census informa revisão mensal usualmente no 17.º dia útil e informa a transição dos arquivos por lugar para um arquivo nacional combinado em fevereiro de 2027. [Amostra e documentação](https://www.census.gov/construction/bps/sample.html) explicam cobertura e revisões.

**Campos/utilidade:** contagens de unidades e edifícios por tipo de estrutura, valor agregado e geografia/período, conforme [documentação metodológica](https://www.census.gov/construction/bps/methodology.html). Não contém identificação de obra, owner, applicant, contractor ou developer. Serve como referência de cobertura/tendência, nunca como universo nominal de empreendimentos. **Licença:** trabalho federal; a regra geral para obras do governo federal é domínio público sob 17 U.S.C. §105, descrita em [U.S. Government Works](https://resources.data.gov/open-licenses/); confirmar aviso do arquivo específico antes de redistribuir. **Automação:** arquivos de dados publicados diretamente; coleta automatizada e limites específicos não verificados. **Pessoal:** sem dados pessoais de indivíduos. **Estado:** lido; sem arquivo baixado.

## FL — Florida

### Alvarás: Miami-Dade County, Building Permit

Conjunto concreto: camada GIS [MDC.BuildingPermit — metadados](https://gisweb.miamidade.gov/GISSelfServices/Data/HTML/BuildingPermit.htm); serviço ArcGIS [MD_LandInformation/MapServer](https://gisweb.miamidade.gov/arcgis/rest/services/MD_LandInformation/MapServer). A ficha identifica classe vetorial de pontos; pode ser consumida como serviço GIS, e o portal permite exportação conforme configuração do serviço. A camada contém alvarás dos últimos três anos e é recriada semanalmente. Campos documentados incluem `PERMITID`, `ADDRESS`, `STNDADDR`, `UNIT`, `PROCNUM`, `FOLIO`, `GEOFOLIO`, `TYPE`, `ISSUDATE`, `STATUS`, `PROPUSE`, `APPTYPE`, descrições de categoria e datas de inspeção/conclusão. Ver lista de atributos na mesma ficha.

Identifica registro/local do alvará e imóvel; a ficha não documenta um campo que prove incorporador ou developer. **Termos/licença:** acesso “Public Access”; restrição de uso publicada é escala cartográfica 1:3.600, não uma licença aberta geral. Reutilização e automação: **não verificadas**. A própria ficha registra atraso possível de geocodificação e metadados antigos (última atualização 2009), apesar da frequência semanal indicada. Não representa todas as cidades do condado. **Pessoal:** a lista de campos publicada não mostra nomes de indivíduos; endereços de imóveis são dados de localização. **Decisão:** candidato a confirmação geográfica, condicionado a esclarecer termos antes de persistir/coletar em lote. Lido; serviço não consultado.

### Registro empresarial: Florida Sunbiz quarterly data

[Data Downloads](https://dos.fl.gov/sunbiz/other-services/data-downloads/) oferece arquivos trimestrais de corporações/LLCs/LPs; [Quarterly Data](https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data) descreve arquivos `cordata.zip`, em partes, com dados no estado da geração. Os registros são texto de largura fixa, sem cabeçalho; layouts/definições são publicados na página de [Data Usage Guide](https://dos.fl.gov/sunbiz/other-services/data-downloads/data-usage-guide/). Busca individual também disponível em [Sunbiz Search](https://dos.fl.gov/sunbiz/search/), incluindo entidade/número e dados cadastrais.

Atualização trimestral (jan/abr/jul/out). Os arquivos podem exceder 100 MB; tamanho de cada parte não foi verificado e nenhum foi baixado. **Licença/termos:** não localizei licença de reutilização explícita; automação não verificada. A busca pública não equivale a autorização de varredura. **Pessoal:** registros empresariais podem associar endereços e agentes/pessoas; não coletados. **Decisão:** não baixar sem conferir previamente tamanho individual e termos; busca manual pontual somente. Lido.

### Licenças de empreiteiro: DBPR Construction Industry

[Public Records — Construction Industry](https://www2.myfloridalicense.com/construction-industry/public-records/) lista conjuntos de dados públicos do DBPR para licenças de construção; [Read Me/Disclaimer](https://www2.myfloridalicense.com/public-records-read-medisclaimer/) descreve arquivos eletrônicos ASCII delimitados por vírgula/aspas, download público e atualização semanal, com campos possivelmente vazios. A página disponibiliza arquivo “Construction”; tamanho e cabeçalho exato não verificados nesta leitura. A licença do DBPR associa uma empresa qualificadora a titular individual, portanto licença pessoal não deve ser tratada automaticamente como identidade do developer.

**Termos/licença:** registro público e download sem custo, mas não localizei licença aberta explícita; automação/reuso não verificados. **Pessoal:** cadastro de licença pode conter nomes/endereço de pessoa física; não reproduzidos. **Decisão:** verificar tamanho e cabeçalho e filtrar dados pessoais antes de avaliar uso; sem coleta nesta pesquisa. Lido.

### Condomínios: DBPR Condominiums / Timeshares / Mobile Homes

Conjunto: [Public Records](https://www2.myfloridalicense.com/condos-timeshares-mobile-homes/public-records/) e [layout/readme](https://www2.myfloridalicense.com/sto/documents/readme.pdf). Arquivos de registro públicos, texto ASCII delimitado por vírgula; atualização semanal segundo o readme. Para o arquivo `Condominiums`, os campos divulgados incluem número de projeto/arquivo, nome do condomínio, condado, endereço, unidades, datas/status e dados de entidade administradora. O “Developer Summary Report” lista endereço do developer, condado, projeto, número e tipo. É cadastro de condomínios registrados, não prova de início de obra nem anúncio de lançamento. Arquivos não baixados; tamanho não verificado.

**Termos/licença:** registros públicos sob lei estadual de registros (cap. 119), sem licença de reutilização explícita identificada; automação não verificada. **Pessoal:** registros relacionados podem conter pessoas e endereços; não copiados. **Decisão:** fonte estadual concreta para localizar projetos, sujeita a validação de licença/tamanho e filtro. Lido.

## TX — Texas

### Alvarás: Dallas OpenData, Building Permits

Conjunto [Building Permits, `e7gq-4sah`](https://www.dallasopendata.com/Services/Building-Permits/e7gq-4sah), com exportação CSV/Excel e recurso SODA disponível na página do conjunto. Cobre alvarás emitidos pela cidade desde janeiro de 2018, atualização diária; metadados indicavam atualização em 2026-12-03. Colunas exatas: `Permit Number`, `Permit Type`, `Issued Date`, `Mapsco`, `Contractor`, `Value`, `Area`, `Work Description`, `Land Use`, `Street Address`, `Zip Code`.

`Contractor` é o empreiteiro registrado no alvará, não necessariamente developer. **Termos/licença:** [termos do Dallas OpenData](https://www.dallasopendata.com/stories/s/Terms-of-Use-for-Dallas-OpenData/5dr7-2kgq) vinculam o uso ao aceite dos termos, inclusive ao baixar/usar; não concedem titularidade ou direitos de propriedade intelectual. Não é licença aberta irrestrita. A página marca atualização automatizada do dataset; uso automatizado por terceiro além da interface não verificado. **Pessoal:** os campos publicados são de empresa/obra/local, sem campo de pessoa indicado no esquema consultado; nomes empresariais podem ser de empresário individual. **Decisão:** melhor primeiro conjunto local para avaliação, após ler/aceitar os termos aplicáveis. Lido; API/CSV não consultados.

### Alvarás e parcelamento: Houston

Para alvarás, [Sold Permits Search](https://cohtora.houstontx.gov/approot/soldpermits/online_permit.htm) oferece consulta pública pontual por endereço e filtros de tipo/uso; a página não publica esquema de exportação, API nem licença para coleta automatizada. Não tratar como dataset em lote.

Conjunto de parcelamento: [Plat Activity Reports](https://www.houstontx.gov/planning/developregs/dev-reports), Excel `.xlsx`, relatório da reunião futura da Planning Commission, atualizado por agenda (reuniões em geral quinzenais). Página oficial diz que cada linha traz informação locacional, do plat e do applicant. Os arquivos de arquivo possuem datas de 2026; link recente visível em 2026-12-03. É atividade de plats/replats/variâncias que serão consideradas, não aprovação final nem prova de obra. **Termos/licença:** não localizei licença de reutilização nem permissão explícita para automação. **Pessoal:** campo applicant pode identificar pessoa; não acessar/registrar dados individuais. Não usar o formulário de inscrição por e-mail da página. Lido; arquivo não baixado.

### Registro empresarial: Texas Comptroller, Active Franchise Taxpayers

Conjunto estadual listado em [Search Datasets](https://comptroller.texas.gov/transparency/open-data/search-datasets/): `Active Franchise Taxpayers`, transferido ao portal oficial de dados abertos do Texas. A página o descreve como dado bruto, legível por máquina e independente de plataforma; arquivo, esquema, frequência e licença do registro específico não foram confirmados nas páginas acessadas.

O [Taxable Entity Search](https://comptroller.texas.gov/taxes/franchise/account-status/search.php) permite consulta nominal. A API de dados públicos exige chave, por isso não foi usada nem solicitada ([documentação](https://api-doc.comptroller.texas.gov/public-data/)). Os arquivos de solicitações de registros fiscais no [Comptroller](https://comptroller.texas.gov/data/openrec/requests/taxfiles.php) podem exigir conta no sistema seguro; excluídos do escopo. **Termos/licença/automação:** não verificados para o item de portal. **Pessoal:** não avaliado no esquema. **Decisão:** a página estadual localiza o conjunto, mas não recomendável integrar até confirmar esquema, licença e método sem chave/cadastro. Lido.

### Licenças de empreiteiro: TDLR

O [TDLR License Search](https://www.tdlr.texas.gov/LicenseSearch/) e [pesquisa de licença/estabelecimento](https://www.tdlr.texas.gov/LicenseIdSearch) permitem busca pública de licenças reguladas, inclusive por estabelecimento ou indivíduo e tipo. Isso cobre ofícios regulados específicos (por exemplo, HVAC, elétrica e elevadores), não um cadastro universal de construtoras/developers. A pesquisa examinada não identificou arquivo estadual agregado para download. **Termos/licença:** licença de reutilização e permissão para automação não localizadas. **Pessoal:** a busca distingue licenças individuais e de estabelecimento; não coletar nomes individuais. **Decisão:** usar apenas para verificação manual de uma licença indicada por outra evidência. Lido; nenhuma busca de nome realizada.

### Lançamentos/subdivisions

Não localizei um cadastro estadual de public offering plans equivalente ao da Califórnia/Nova York. O conjunto municipal concreto de Houston descrito acima é a opção de descoberta de plats; registros oficiais do condado/county clerk não formam, nas fontes examinadas, um dataset estadual único com esquema/licença publicados. Não inferir developer a partir de applicant.

## CA — California

### Alvarás: Los Angeles, Building Permits Feb'15-Present

Conjunto [Building Permits Feb'15-Present, `6q2s-9pnn`](https://data.lacity.org/City-Infrastructure-Service-Requests/Building-Permits-Feb-15-Present/6q2s-9pnn), no portal Socrata, com exportação/API do próprio portal em CSV/JSON. O esquema divulgado inclui endereço/identificadores da obra, tipo/status/datas e campos de applicant e contractor; alguns campos podem conter nome e endereço de pessoa. A página/metadados devem ser conferidos no uso para o último `issue_date`: o título “Present” sozinho não prova atualização recente. Tabela indicada como frequência diária no catálogo, mas atualidade da carga não testada.

**Termos:** [termos do LA Open Data](https://data.lacity.org/terms-of-use) proíbem “collect or store personally identifiable or private information of any third party without written City authorization”. A política geral de dados abertos não remove essa restrição de privacidade. **Automação:** portal disponibiliza API/exportação, mas limite/cadência permitida não verificados. **Decisão:** não coletar o conjunto bruto; possível uso só depois de confirmar autorização/termos e excluir campos pessoais. Lido; API não consultada.

### Registro empresarial: California Secretary of State

[Business Entity Records — Information Requests](https://www.sos.ca.gov/business-programs/business-entities/information-requests) oferece busca pública por entidade/número e documentos empresariais. A busca HTML identifica nome, número, tipo/status, jurisdição/data e endereço cadastral/agent; não localizei arquivo estadual bulk aberto ou API de download no recurso examinado. Os documentos de filing podem ter campos adicionais. **Atualização:** busca online; cadência não indicada na página consultada. **Licença/termos:** não encontrei licença de reutilização para a base; termos do [bizfile](https://www.sos.ca.gov/business-programs/bizfile/privacy-warning-terms-and-conditions-use) não estabelecem licença para raspagem dessa busca. **Automação:** não verificada. **Pessoal:** endereços de agent e documentos podem conter dados de pessoas; evitar coleta. **Decisão:** consulta manual pontual; insuficiente como base bulk. Lido; sem buscas de entidades.

### Licenças de empreiteiro: CSLB List by Classification

Conjunto concreto [CSLB Public Data Portal — List by Classification](https://www.cslb.ca.gov/OnlineServices/DataPortal/ListByClassification), selecionável por até dez classificações e exportado em Excel `.xls`. Campos publicados: `License Number`, `Business Name`, `Address`, `Telephone Number`, `License Status`, `Classification(s)` e, opcionalmente, bond e workers’ compensation. Inclui licenças renovadas e reflete o momento do download; mudança de status pode ocorrer depois. Sem custo. **Licença/termos:** página declara preço zero, mas não licença de reuso aberta; automação não explicitamente permitida. **Pessoal:** endereço/telefone de negócio podem identificar operador individual; e-mail não é fornecido. **Decisão:** candidato para validação manual de empreiteiro; confirmar termos e filtrar pessoa física. Lido; sem exportar.

### Public offering de subdivisions: California DRE

Conjunto [New Subdivision Filing List](https://www.dre.ca.gov/developers/NewSubFilingList.html): lista mensal estadual, arquivos Excel `.xlsx`, publicada por mês; a página diz que inclui todas as novas aplicações de Public Report recebidas naquele mês e é ordenada por condado. Campos descritos: nome/endereço/telefone do developer conforme a aplicação, número do arquivo, nome da subdivision e condado; localização disponível da subdivision é somente o condado, outros endereços são do developer. Não representa emissão/aprovação final nem obra iniciada.

Consulta complementar: [Subdivided Public Report Lookup](https://sprls.dre.ca.gov/), por número, nome, condado ou subdivider; relatórios disponíveis após período indicado no sistema, sem API identificada. **Licença/termos:** Excel público, porém sem licença explícita de reutilização ou permissão de automação localizada. **Pessoal:** developer/contatos podem ser pessoa natural; não reproduzidos. **Decisão:** melhor sinal estadual de aplicação a public report; uso pontual após validar termos, data e localização exata. Lido; arquivos e busca não acessados.

## NY — New York

### Alvarás: NYC DOB NOW: Build — Approved Permits

Conjunto [DOB NOW: Build — Approved Permits, `rbx6-tga4`](https://data.cityofnewyork.us/Housing-Development/DOB-NOW-Build-Approved-Permits/rbx6-tga4), exportável pelo portal NYC Open Data e com API SODA. Registro cobre permissões aprovadas emitidas no sistema DOB NOW; metadados declaram atualização diária. Campos do conjunto incluem número de permit/work permit e filing, motivo/tipo de trabalho, endereço, borough, block/lot/BIN, datas, tipo de licença do permittee e dados de owner/applicant/contractor quando fornecidos. A própria cidade adverte que DOB NOW cobre apenas os tipos migrados para o sistema e exclui elétrica, elevadores e LAA; para legado há conjuntos BIS separados ([DOB — applications and permits](https://www.nyc.gov/site/buildings/dob/building-applications-permits.page)). Permitee/owner/applicant não provam developer.

**Termos:** política de [NYC Open Data](https://cityofnewyork.github.io/opendatatsm/publicpolicies.html) prevê acesso público aos conjuntos sem requisito de cadastro ou licença de uso; termos de agência/site continuam aplicáveis e podem impor limites. O catálogo marca o conjunto como automatizado/API; limites práticos não testados. **Pessoal:** campos de owner/applicant podem conter nomes/endereço; não copiar registros. **Decisão:** melhor fonte municipal para piloto de permissões, complementada por legado e filtragem de PII. Lido; API não consultada.

### Registro empresarial: NY Department of State

[Corporation & Business Entity Database — FAQ](https://dos.ny.gov/faqs-corporations-business-entities) descreve busca HTML atualizada diariamente para corporations, LLC, LP e LLP. Campos: nome atual, data de organização, jurisdição, condado, endereço para service of process, agente registrado quando designado e status; corporações também podem ter nome/endereço de CEO e local principal. Não encontrei conjunto bulk aberto gratuito. A consulta por nome é pública; acesso direto automatizado ao índice via serviço drawdown custa US$0,75 por transação e requer depósito mínimo de US$100, portanto não se enquadra no custo zero. **Licença/automação:** sem licença de reutilização para a busca; automação não verificada. **Pessoal:** pode apresentar CEO/agent e endereços. **Decisão:** não usar acesso drawdown; busca manual pontual não substitui base empresarial aberta. Lido; sem consulta.

### Licenças: NYC DOB License Info

NYC não representa todo o estado. A página municipal [Licensing Reporting](https://www.nyc.gov/site/buildings/dob/licensing-reporting.page) aponta para o conjunto NYC Open Data [DOB License Info — Active GCs, `cnwx-a5xx`](https://data.nyc.gov/d/cnwx-a5xx/visualization). A visualização mostra dados em páginas; campos visíveis incluem número de licença (`License SL No`) e tipo (`License Type`), e o esquema completo requer inspeção do conjunto. Atualização e formato exato não confirmados na ficha consultada. **Licença/termos:** política NYC Open Data acima; confirmar termos do dataset antes de uso. A existência de visualização pública não confirma automação/endpoint nem política de coleta. **Pessoal:** conjunto pode conter titulares individuais; não coletar nem copiar nomes. **Decisão:** verificação manual local de licença, não uma lista estadual nem fonte de empreendimento. Lido; sem busca.

### Planos de oferta: NY Attorney General Real Estate Finance Database

Consulta [Real Estate Finance Database](https://offeringplandatasearch.ag.ny.gov/REF/) para planos de ofertas de coop/condomínio/HOA/timeshare. Pesquisa por nome do plano, endereço ou número; resultados permitem identificar empreendimento/plano e informação de filing, como categoria, unidades e sponsor. Documentos integrais não são apresentados como download aberto no portal. Atualização acompanha processamento dos filings; cadência/atraso exato não verificado. **Licença/termos:** portal de consulta pública, sem API, licença de reutilização ou permissão de automação localizadas; não solicitar cópia via FOIL nesta tarefa. **Pessoal:** sponsor/principals e endereços podem identificar pessoas; não coletar. **Decisão:** descoberta manual como evidência de oferta registrada; não tratar como obra ou licença de construção. Lido; sem busca.

## Comparativo e ponto de partida

| Estado | Alvará/obra | Empresas | Licenças | Lançamentos/subdivisions | BPS |
|---|---|---|---|---|---|
| FL | Miami-Dade GIS, 3 anos, semanal; termos de reuso não claros | Sunbiz trimestral; arquivos possivelmente >100 MB | DBPR Construction, arquivo semanal | DBPR Condominium registry, semanal | Agregado estadual, não nominal |
| TX | Dallas CSV/API diário; Houston é busca pontual | Comptroller Active Franchise Taxpayers, esquema/termos ainda a confirmar | TDLR por ofício regulado, sem bulk localizado | Houston Plat Activity `.xlsx`, por agenda | Agregado estadual, não nominal |
| CA | LA `6q2s-9pnn`; atenção a PII e atualidade | SOS busca HTML, sem bulk localizado | CSLB `.xls` gratuito por classificação | DRE lista mensal `.xlsx` de aplicações | Agregado estadual, não nominal |
| NY | NYC DOB NOW `rbx6-tga4` diário; cobertura parcial do DOB | NY DOS busca diária, sem bulk gratuito localizado | NYC DOB `cnwx-a5xx`, apenas municipal e termos a confirmar | NY AG REF, busca manual de planos | Agregado estadual, não nominal |

**Ordem recomendada para prova manual de cobertura, sem coleta ainda:**

1. **Dallas**: esquema CSV/API e frequência diária publicados, com contractor e endereço, mas aceite de termos é exigido; revisar termos antes de qualquer extração.
2. **California DRE**: lista mensal de novas aplicações e condado, boa evidência regulatória; não confundir filing com lançamento/obra.
3. **NYC DOB NOW**: conjunto diário com campos de obra, mas apenas parte dos tipos de licença e com cuidado especial para PII.
4. **Miami-Dade GIS**: boa localização e atualização declarada, mas metadados antigos e licença/reuso não esclarecidos.
5. **Houston Plat Activity**: candidato de evidência local, porém a página declara applicant e agenda futura, não aprovação; sem licença clara e sem inscrição por e-mail.

Para cada estado, cruzar alvará/registro público com evidência própria do empreendimento antes de atribuir incorporador. Não converter owner, applicant, contractor, permittee ou sponsor em developer sem documento que estabeleça essa relação. Licença, automação e retenção de informação pessoal devem ser resolvidas antes de qualquer ingestão. A amostra não mediu cobertura estatística por município.

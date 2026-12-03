# APIs Oficiais de Busca Web — Grátis e Sem Cartão (F0)

- **Data de acesso:** 2026-12-03
- **Método:** Apenas **lido** (consulta HTTP GET a páginas públicas de documentação/preços e busca web; nenhuma conta/chave criada, nenhuma chamada de API executada, nenhum CAPTCHA contornado).
- **Pergunta:** Quais APIs **oficiais** de busca web permitem, hoje, uso automatizado de graça e **sem cartão de crédito no cadastro**?

---

## Resumo comparativo

| API | Aceita novos clientes? | Cota grátis | Exige cartão / faturamento no cadastro? | Armazenar resultados / Uso comercial | Suporte pt-BR / região BR | Veredito |
|---|---|---|---|---|---|---|
| **Google Custom Search JSON API** | **Não** (fechada; encerra em 2027-01-01) | 100/dia *(só legados)* | Não para cota legada; sim para excedente | Não verificado (descontinuada) | Sim *(legado)* | **não usar** |
| **Brave Search API** | Sim | Até US$ 20/mês em créditos *(ou US$ 5/mês conforme plano)* | **Sim** (cartão obrigatório) | Depende do plano (não verificado em detalhe) | Sim *(não verificado na página lida)* | **não usar** |
| **Mojeek Search API** | Sim | Crédito de teste no Startup Plan | **Sim** (cartão bancário obrigatório) | `Storage Rights` listado no Startup Plan | Não verificado | **não usar** |
| **Yandex Search API** | Não verificado *(CAPTCHA)* | Não verificado *(CAPTCHA)* | Não verificado *(CAPTCHA; busca aponta billing + cartão)* | Não verificado *(CAPTCHA)* | Não verificado | **não verificado** |
| **Bing Search API (v7)** | **Não** (desligada em 2025-08-11) | — | — | — | — | **não usar** |
| **Tavily Search API** *(extra)* | Sim | 1.000 créditos/mês | **Não** (`No credit card required`) | Uso interno permitido; armazenamento de `Output` **não autorizado explicitamente**; retém/treina IA com consultas (6.5) | `country=brazil` sim; `pt-BR` não verificado | **não verificado** |
| **Exa Search API** *(extra)* | Sim | US$ 10/mês + US$ 10 bônus (Starter) | **Não** (`no payment method required`) | **Proíbe** baixar/copiar/armazenar resultados (4.2(a)); Starter diz `For Individuals`; licença perpétua sobre consultas (1.2(c)) | `userLocation` ISO-2 (`BR`); `pt-BR` não verificado | **não usar** |
| **DuckDuckGo Instant Answer API** *(extra)* | Sim | Grátis sem chave | **Não** | Não retorna resultados de busca web orgânica | Não aplicável | **não usar** |

---

## Detalhamento por API

### 1. Google Programmable Search / Custom Search JSON API
- **Fonte oficial (lida em 2026-12-03, HTTP 200):** https://developers.google.com/custom-search/v1/overview
- **Trechos literais:**
  - *"Note: The Custom Search JSON API is closed to new customers. Vertex AI Search is a favorable alternative for searching up to 50 domains."*
  - *"Existing Custom Search JSON API customers have until January 1, 2027 to transition to an alternative solution."*
  - *"This API is not available for new customers. Custom Search JSON API provides 100 search queries per day for free. If you need more, you may sign up for billing in the API Console. Additional requests cost $5 per 1000 queries, up to 10k queries per day."*
- **Cota grátis:** 100 consultas/dia (apenas para clientes existentes até 2027-01-01).
- **Cartão/faturamento:** Não exigido para a cota legada de 100/dia; exigido para excedente.
- **Armazenar resultados / uso comercial:** `não verificado` (desnecessário aprofundar pois a API está fechada para novos clientes).
- **Suporte pt-BR / região:** Suportado historicamente via parâmetros `lr`/`gl` (não retestado).
- **Aceita clientes novos:** **Não.**
- **Veredito:** **`não usar`**.

---

### 2. Brave Search API
- **Fonte oficial (lida em 2026-12-03, HTTP 200):** https://brave.com/search/api/
- **Trechos literais:**
  - *"Up to $20 in free calls every month · Prepaid credits, no subscription"*
  - *"Why do you ask for a credit card? To prevent abuse. Brave uses prepaid credits, not subscriptions, so you're only charged for credits you choose to buy."*
- **Cota grátis:** Créditos mensais gratuitos (página principal cita até US$ 20/mês em chamadas gratuitas; páginas secundárias citam US$ 5/mês no plano Search a US$ 5/1.000 reqs).
- **Cartão/faturamento:** **Sim — exige cartão de crédito no cadastro** (incompatível com a regra 1 do `AGENTS.md`).
- **Armazenar resultados / uso comercial:** `não verificado` nos termos completos (exige login no dashboard para termos específicos de cada plano).
- **Suporte pt-BR / região:** `não verificado` na página principal lida.
- **Aceita clientes novos:** **Sim.**
- **Veredito:** **`não usar`** (exige cartão de crédito no cadastro).

---

### 3. Mojeek Search API
- **Fonte oficial (lida em 2026-12-03, HTTP 200):** https://www.mojeek.com/services/search/web-search-api/
- **Trechos literais:**
  - *"Is there a free Search API available for testing? Yes, sign up to our Startup Plan and claim a free credit. A bank card is required to open an account however no automatic payments are processed..."*
  - *"Startup £2 per 1,000 requests 5 Queries /sec 100,000 Queries /day Storage Rights AI Usage Web Search Focus Up to 10"*
- **Cota grátis:** Apenas crédito inicial de teste no Startup Plan (não há cota mensal gratuita recorrente documentada).
- **Cartão/faturamento:** **Sim — exige cartão bancário no cadastro** (`A bank card is required to open an account`).
- **Armazenar resultados / uso comercial:** A tabela do plano Startup lista explicitamente `Storage Rights` (sem detalhamento de termos na página lida — detalhes contratuais: `não verificado`).
- **Suporte pt-BR / região:** `não verificado`.
- **Aceita clientes novos:** **Sim.**
- **Veredito:** **`não usar`** (exige cartão bancário no cadastro e não possui cota grátis recorrente).

---

### 4. Yandex Search API (Yandex Cloud / AI Studio)
- **Fonte oficial tentada (2026-12-03):** https://yandex.cloud/en/docs/search-api/pricing
- **Resultado do acesso direto:** Redirecionou para página de CAPTCHA (`https://yandex.cloud/showcaptcha?...`). Conforme regra 3 do `AGENTS.md`, o CAPTCHA **não** foi contornado.
- **Cota grátis / Cartão / Termos / pt-BR / Novos clientes:** **`não verificado`** diretamente na fonte oficial devido ao CAPTCHA. *(Nota: resultados de busca web indicam que o Yandex Search API é cobrado por requisição no Yandex Cloud e exige conta de faturamento ativa com cartão de crédito/débito, mas isso não pôde ser confirmado diretamente na página oficial.)*
- **Veredito:** **`não verificado`** (e provável `não usar` se exigir conta de faturamento com cartão).

---

### 5. Bing Search API (v7)
- **Fontes consultadas (2026-12-03):**
  - https://learn.microsoft.com/en-us/bing/search-apis/bing-web-search/overview → redirecionou (HTTP 200) para arquivo de versões descontinuadas: https://learn.microsoft.com/en-us/previous-versions/bing/search-apis/bing-web-search/overview
  - https://www.microsoft.com/en-us/bing/apis/bing-web-search-api → timeout na leitura direta.
  - Confirmação secundária na página oficial da Brave (https://brave.com/search/api/, HTTP 200): *"Microsoft retired the Bing Search APIs."*
  - Busca web sobre o anúncio oficial da Microsoft confirma o desligamento definitivo em **11 de agosto de 2025** (*August 11, 2025*), com migração sugerida para *Grounding with Bing Search* no Azure AI Foundry (serviço pago no Azure, não é API JSON gratuita sem cartão).
- **Aceita clientes novos:** **Não (desligada em 2025-08-11).**
- **Veredito:** **`não usar`**.

---

### 6. Outras APIs oficiais encontradas

#### 6.1 Tavily Search API
- **Fontes oficiais (lidas por inteiro em 2026-12-03, HTTP 200):**
  - Preços/créditos: https://docs.tavily.com/documentation/api-credits
  - Termos de Serviço (*Last updated: May 4, 2026*): https://www.tavily.com/terms
  - Política de Privacidade (*Last updated: November 24, 2025*): https://www.tavily.com/privacy
  - Documentação `/search`: https://docs.tavily.com/documentation/api-reference/endpoint/search
- **Cota grátis e cartão (`api-credits`):**
  - *"You get 1,000 free API Credits every month. No credit card required."* / *"Free : 1,000 credits/month"*.
- **Armazenar / cachear resultados:** **Não autorizado explicitamente nos termos.** A Seção 3.2(i) veda copiar ou criar obras derivadas dos Serviços (*"Customer will not, in whole or in part: (i) modify, copy, disclose, alter, translate or create derivative works of the Services"*), e não há cláusula expressa autorizando armazenamento ou cache persistente de `Output`.
- **Uso comercial:** Permitido para **uso interno de negócio**, vedando revenda/sublicenciamento dos Serviços (Seções 2 e 3.2): *"solely for Customer’s internal business purposes, including for integration with Customer Applications."*
- **Plano grátis para empresa ou só indivíduo:** O preâmbulo abrange pessoa física ou jurídica (*"whether as an individual, company, or other legal entity"*). A Seção 5 (*Free Trial*) não limita o plano gratuito a indivíduos, mas reserva à Tavily o direito de impor limites ou encerrá-lo a qualquer momento (*"We may impose, at any time and at our sole discretion, restrictions on the use of Services under the Free-Trial model... reserve the right to cease the provision of Free-Trials, at any time"*).
- **Uso dos dados de consulta (retenção/treino):** **Retém e pode treinar modelos de IA** (Seção 6.5): *"Tavily and its third-party artificial intelligence service providers may use, process, analyze, and retain Customer Input submitted to the AI Functionality and Outputs generated by the AI Functionality for purposes of training, improving, developing, and enhancing artificial intelligence models, machine learning systems, and related technologies including Tavily’s services."* (A Política de Privacidade confirma retenção pelo período necessário para fornecer e melhorar os Serviços.)
- **Restrições de coleta de dados de terceiros:** Seção 3.2(viii): *"use any data mining, robots, or similar data gathering or extraction methods through the Services (provided, that reasonable use of Tavily APIs in accordance with this Agreement will not constitute a violation of this subsection)"*; Seção 6.4 atribui ao cliente responsabilidade exclusiva por verificar/validar `Outputs`.
- **Suporte a `pt-BR` / país `BR` na documentação (`/search`):** Parâmetro `country` suporta explicitamente `brazil` (*"Boost search results from a specific country... Available only if topic is general. Available options: ... brazil ..."*). Há parâmetros `language` e `filter_by_language` no schema, mas a lista de suporte explícito a `pt-BR` não foi localizada no trecho lido (`não verificado`).
- **Aceita clientes novos:** **Sim.**
- **Veredito:** **`não verificado`** *(embora não exija cartão e permita uso interno de negócio, os termos **não autorizam explicitamente armazenar/cachear resultados**, além de preverem retenção e uso de consultas/saídas para treino de IA na Seção 6.5)*.

#### 6.2 Exa Search API
- **Fontes oficiais (lidas por inteiro em 2026-12-03, HTTP 200):**
  - Preços: https://exa.ai/pricing
  - Termos de Serviço (PDF): https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf
  - Documentação `/search`: https://exa.ai/docs/reference/search
- **Cota grátis e cartão (`pricing`):**
  - *"Starter Free $10 credits a month plus a $10 bonus, no payment method required For Individuals"*.
- **Armazenar / cachear resultados:** **PROIBIDO** sem permissão por escrito (Seção 4.2(a) do PDF): *"You may not... (a) download, modify, copy, distribute, transmit, display, perform, reproduce, duplicate, publish, license, create derivative works from, or offer for sale any information contained on, or obtained from or through, the Services, except for temporary files that are automatically cached by your web browser for display purposes, or as otherwise expressly permitted in these Terms or by us in writing;"*
- **Uso comercial / plano grátis para empresa ou só indivíduo:** Os Termos contemplam empresas no preâmbulo (*"on behalf of a company or other business entity"*) e mencionam uso interno na Seção 7.1.2 (*"for their own internal business purposes"*), mas a página de preços restringe o plano gratuito Starter a **`For Individuals`**.
- **Uso dos dados de consulta (retenção/treino):** **Licença perpétua e irrevogável** para armazenar, usar e melhorar produtos/serviços (Seção 1.2(c) do PDF): *"You grant us a nonexclusive, royalty-free, transferable, sub-licensable, worldwide, perpetual and irrevocable license to access, use, host, cache, store, reproduce, transmit, display, publish, distribute, and modify any User Input and Output as needed to provide, develop and improve upon our products and services..."*
- **Restrições de coleta de dados de terceiros:** Seção 4.2(j) do PDF: *"use any robot, spider, crawlers, scraper, or other automatic device, process, software or queries that intercepts, 'mines,' scrapes, extracts, or otherwise accesses the Services to monitor, extract, copy or collect information or data from or through the Services, or engage in any manual process to do the same"*; Seção 1.2(b) veda gerar `Output` violando direitos ou termos de terceiros.
- **Suporte a `pt-BR` / país `BR` na documentação (`/search`):** Parâmetro `userLocation` aceita código de país ISO 3166-1 de duas letras (*"The end user's location, as a two-letter ISO 3166-1 country code (e.g. US)..."*, compatível com `BR`). Filtro explícito de idioma `pt-BR` não localizado (`não verificado`).
- **Aceita clientes novos:** **Sim.**
- **Veredito:** **`não usar`** *(a Seção 4.2(a) proíbe expressamente baixar, copiar ou armazenar informações obtidas pelos Serviços fora do cache temporário do navegador; além disso, o plano Starter indica `For Individuals` e a Seção 1.2(c) concede licença perpétua sobre consultas e resultados)*.

#### 6.3 DuckDuckGo Instant Answer API
- **Fonte (busca web, 2026-12-03):** https://duckduckgo.com/api (não retorna resultados orgânicos de busca web, apenas *zero-click instant answers* como resumos da Wikipédia).
- **Veredito:** **`não usar`** (não é API de busca web geral).

---

## Conclusão prática para o piloto
- **Nenhuma API oficial de busca web pesquisada recebeu veredito `usar` hoje** sob os critérios acumulados do projeto (grátis + sem cartão de crédito no cadastro + permissão explícita para armazenar resultados + uso comercial).
- Das 5 candidatas clássicas: **Google CSE** fechada para novos clientes (encerra em 2027-01-01), **Bing Search API** desligada em 2025-08-11, **Brave** e **Mojeek** exigem cartão no cadastro, e **Yandex** retornou CAPTCHA (`não verificado`).
- Entre as APIs modernas sem cartão: **Exa** é **`não usar`** (a Seção 4.2(a) dos Termos proíbe baixar/copiar/armazenar informações obtidas fora do cache temporário do navegador, além de `For Individuals` no Starter); **Tavily** fica **`não verificado`** (não exige cartão e permite uso interno de negócio, mas seus Termos não autorizam explicitamente armazenar/cachear resultados e permitem retenção/treino de IA com consultas e saídas na Seção 6.5).

# F0-10 (Parte A) — Fontes de Presença Digital (Piloto de 300)

- **Data de acesso / verificação:** 2026-12-03
- **Escopo:** Complemento de `docs/research/fontes.md` (item 5 de `docs/reviews/F0-07-fontes.md` e §6 do brief): diretórios comerciais, sites próprios, plataformas de agendamento (barbearia, salão, clínica), delivery além do iFood e buscadores.
- **Regras aplicadas:** Apenas fontes públicas; nenhum dado de empresa consultado; sem login, sem cartão, sem contorno de bloqueio nem troca de User-Agent (`Python-urllib` padrão, 1 GET simples por página pública).

---

## 1. Diretórios comerciais

| Fonte | Termos sobre acesso automatizado (link + trecho) | API / Dados abertos | `robots.txt` (**testado** em 2026-12-03) | Veredito | Como verificar presença **sem** coletar em massa |
|---|---|---|---|---|---|
| **Solutudo** (`solutudo.com.br`) | **`não verificado`** (`robots.txt` bloqueado com 403; termos não acessados). | `não verificado` (sem API pública gratuita documentada). | `GET https://www.solutudo.com.br/robots.txt` → **`HTTP 403`** (`testado`). | **`não usar`** | Não raspar. Se um estabelecimento publicar link do Solutudo em seu próprio site, registrar como referência externa sem varredura. |
| **GuiaMais** (`guiamais.com.br`) | **`não verificado`** (`robots.txt` bloqueado com 403; termos não acessados). | `não verificado` (sem API pública gratuita documentada). | `GET https://www.guiamais.com.br/robots.txt` → **`HTTP 403`** (`testado`). | **`não usar`** | Não raspar. Mesma regra acima: apenas se citado pelo próprio estabelecimento. |
| **TeleListas** (`telelistas.net`) | **`não verificado`** (domínio não resolveu DNS). | `não localizado`. | `GET https://www.telelistas.net/robots.txt` → **`URLError: getaddrinfo failed`** (`testado`). | **`não usar`** | Indisponível / fora do ar na data do teste. |

---

## 2. Sites próprios / institucionais (e infraestrutura pública de domínio)

| Fonte | Termos sobre acesso automatizado (link + trecho) | API / Dados abertos | `robots.txt` / Endpoint (**testado** em 2026-12-03) | Veredito | Como verificar presença **sem** coletar em massa |
|---|---|---|---|---|---|
| **Sites próprios das empresas** (domínio `.com.br` / `.com`) | Varia por site; cada domínio pode ter termos próprios e `robots.txt`. Sem termos globais únicos (`não aplicável`). | Não há API padronizada; alguns sites expõem `sitemap.xml`, `schema.org` (JSON-LD) e metadados OpenGraph. | Testado **por domínio** antes da visita: `ics/fetch.py` deve ler `/robots.txt` do domínio alvo e respeitar `Disallow` e `Crawl-delay`. | **`usar com limite`** | Visita pontual (1–3 páginas: home, `/contato`, `/sobre`) **somente** para URLs já descobertas (via OSM/Geofabrik, Common Crawl ou link confirmado), respeitando `robots.txt`, rate limit conservador e sem baixar mídia pesada. |
| **Registro.br — RDAP público** (`rdap.registro.br`) | A resposta JSON do próprio endpoint (`testado` em 2026-12-03) traz o aviso oficial **Use and Privacy Policy** ([registro.br/upp](https://registro.br/upp)): *"Copyright (c) Nic.br - Use of this data is governed by the Use and Privacy Policy. **Distribution, commercialization, reproduction, and use for advertising or similar purposes are expressly prohibited.**"* | **Sim — API pública gratuita** sem conta/cartão (`application/rdap+json`), mas sujeita à restrição de uso comercial/publicitário acima. | `GET https://rdap.registro.br/domain/registro.br` → **`HTTP 200`** (`application/rdap+json`, `testado`). | **`não usar`** *(para piloto comercial)* | A cláusula proíbe expressamente comercialização, reprodução e uso para publicidade ou fins similares, o que conflita com um sistema de inteligência comercial. Não usar no piloto sem avaliação jurídica/decisão do operador. |

---

## 3. Plataformas de agendamento (barbearia, salão, clínica)

| Fonte | Termos sobre acesso automatizado (link + trecho, 1 GET simples em 2026-12-03) | API / Dados abertos | `robots.txt` (**testado** em 2026-12-03) | Veredito | Como verificar presença **sem** coletar em massa |
|---|---|---|---|---|---|
| **Trinks** (`trinks.com` — salão/barbearia) | `GET https://www.trinks.com/Home/TermosDeUso` → **`HTTP 403`** (`testado`). Termos: **`não verificado`**. | Sem API pública gratuita verificada (`não verificado`). | `GET https://www.trinks.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, `Disallow: /HotSite/`, `/Backoffice/`, `/Login/`, `/Perlink/` (`testado`). | **`não usar`** *(para coleta direta)* | Verificar **passivamente**: detectar links para `trinks.com/...` ou widgets embutidos no **site próprio** do estabelecimento. |
| **Booksy** (`booksy.com` — barbearia/salão) | `GET https://booksy.com/pt-br/terms-of-service` → **`HTTP 404`** (`testado`). Termos: **`não verificado`**. | Sem API pública gratuita verificada (`não verificado`). | `GET https://booksy.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, `Disallow: /biz-app/`, `/biz/admin/`, `/pro/*/onboarding/Login?*` (`testado`). | **`não usar`** *(termos não verificados)* | Verificar **passivamente** via link `booksy.com/...` publicado no site próprio do estabelecimento. |
| **Doctoralia** (`doctoralia.com.br` — clínicas/saúde) | `GET https://www.doctoralia.com.br/termos-e-condicoes` → **`HTTP 200`**, mas retornou apenas 1.727 caracteres sem texto de cláusulas (conteúdo via JS) (`testado`). Termos: **`não verificado`**. | Sem API pública gratuita verificada (`não verificado`). | `GET https://www.doctoralia.com.br/robots.txt` → **`HTTP 200`**: `Allow: /`, `Disallow: /stats.php`, `/ajax.php`, `/*ranking-de-medicos*` (`testado`). | **`não usar`** *(termos não verificados + dados pessoais LGPD)* | Verificar **passivamente** via link/widget `doctoralia.com.br` no site próprio da clínica. |

---

## 4. Delivery além do iFood

| Fonte | Termos sobre acesso automatizado (link + trecho, 1 GET simples em 2026-12-03) | API / Dados abertos | `robots.txt` (**testado** em 2026-12-03) | Veredito | Como verificar presença **sem** coletar em massa |
|---|---|---|---|---|---|
| **Aiqfome** (`aiqfome.com`) | `GET https://aiqfome.com/termos-de-uso` → **`HTTP 404`** (`testado`). Termos: **`não verificado`**. | Sem API pública gratuita verificada (`não verificado`). | `GET https://aiqfome.com/robots.txt` → **`HTTP 200`**: `User-Agent: *`, `Allow: /`, `Disallow: /products/`, `/minhas-coisas` (`testado`). | **`não usar`** *(termos não verificados)* | Verificar **passivamente** via link `aiqfome.com/...` publicado no site próprio ou cardápio digital do estabelecimento. |
| **Rappi** (`rappi.com.br`) | `GET https://legal.rappi.com/brazil/termos-e-condicoes-de-uso-de-plataforma-rappi/` → **`HTTP 200`**, mas retornou apenas 26 caracteres de texto (SPA/JS) (`testado`). Termos: **`não verificado`**. | Sem API pública gratuita verificada (`não verificado`). | `GET https://www.rappi.com.br/robots.txt` → **`HTTP 200`**: `Allow: /`, `Disallow: /login`, `/oauth`, `/basket`, `/checkout`, `/post-order` (`testado`). | **`não usar`** *(termos não verificados)* | Verificar **passivamente** via link `rappi.com.br/...` publicado pelo próprio estabelecimento. |
| **Anota AI** (`pedido.anota.ai`) | **`não verificado`** (`robots.txt` bloqueado com 403). | Sem API pública gratuita verificada (`não verificado`). | `GET https://pedido.anota.ai/robots.txt` → **`HTTP 403`** (`testado`). | **`não usar`** *(para coleta direta)* | Verificar **passivamente** detectando links `pedido.anota.ai/...` no site próprio do estabelecimento. |

---

## 5. Buscadores

| Fonte | Termos sobre acesso automatizado (link + trecho, 1 GET simples em 2026-12-03) | API / Dados abertos | `robots.txt` (**testado** em 2026-12-03) | Veredito | Como verificar presença **sem** coletar em massa |
|---|---|---|---|---|---|
| **Google Search** (`google.com`) | [policies.google.com/terms](https://policies.google.com/terms) (`testado` HTTP 200; cláusula específica de scraping no texto completo: `não verificado`, mas `robots.txt` proíbe `/search`). | Custom Search JSON API / Serp: paga ou restrita (fora do orçamento R$ 0). | `GET https://www.google.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, **`Disallow: /search`** (`testado`). | **`não usar`** *(automação de SERP)* | Não automatizar buscas no Google. |
| **Bing** (`bing.com` — Microsoft) | **Contrato de Serviços da Microsoft** ([microsoft.com/pt-br/servicesagreement](https://www.microsoft.com/pt-br/servicesagreement), `testado` HTTP 200 em 2026-12-03): proíbe *"automatizar atividades não autênticas"*, *"manipular os Serviços"* e *"scraping inadmissível"*. | Bing Web Search API (Azure) é paga / exige conta Azure (fora da regra #1). | `GET https://www.bing.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, `Disallow: /academic/profile`, `/academic/search` (`testado`). | **`não usar`** | Não automatizar buscas nem contratar API paga. |
| **DuckDuckGo** (`duckduckgo.com`) | [duckduckgo.com/terms](https://duckduckgo.com/terms) (`testado` HTTP 200; cláusula específica de scraping no texto completo: `não verificado`, mas `robots.txt` proíbe `/lite`, `/html`, `/*?`). | Instant Answer API não é busca web completa (não retorna SERP de empresas locais). | `GET https://duckduckgo.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, **`Disallow: /lite`**, **`Disallow: /html`**, **`Disallow: /*?`** (`testado`). | **`não usar`** | Não automatizar buscas no HTML/Lite do DuckDuckGo. |
| **Brave Search** (`search.brave.com`) | Termos completos da busca: **`não verificado`**. Página oficial da API ([brave.com/search/api/](https://brave.com/search/api/), `testado` HTTP 200 em 2026-12-03): *"Up to $20 in free calls every month · Prepaid credits, no subscription"*. | Brave Search API usa modelo de créditos pré-pagos (exigência de cartão no cadastro não confirmada na página principal: `não verificado`). | `GET https://search.brave.com/robots.txt` → **`HTTP 200`**: `User-agent: *`, **`Disallow: /search`** (`testado`). | **`não usar`** | Não raspar `/search` e não contratar/cadastrar cartão em API pré-paga. |

---

## 6. Resumo estratégico para o piloto de 300 (custo R$ 0, sem coleta em massa)

1. **O que usar diretamente (com limite):**
   - **Sites próprios** já descobertos: visita pontual de 1–3 páginas respeitando `robots.txt` de cada domínio.
2. **Como detectar agendamento e delivery (Trinks, Booksy, Doctoralia, Aiqfome, Rappi, Anota AI) sem raspar essas plataformas:**
   - **Detecção passiva no site próprio:** ao visitar a home/contato do site próprio do estabelecimento, extrair links de saída (`<a href="...">`) e scripts/iframes que apontem para domínios conhecidos de agendamento (`trinks.com`, `booksy.com`, `doctoralia.com.br`) e delivery (`ifood.com.br`, `aiqfome.com`, `rappi.com.br`, `pedido.anota.ai`), além de links de WhatsApp (`wa.me`, `api.whatsapp.com`).
3. **O que não usar no piloto:**
   - **Registro.br RDAP** (política [registro.br/upp](https://registro.br/upp) proíbe comercialização, reprodução e uso publicitário/similar), diretórios comerciais (403/DNS), raspagem de buscadores (`Disallow: /search` ou termos da Microsoft proibindo scraping) e raspagem direta de marketplaces/agendadores.

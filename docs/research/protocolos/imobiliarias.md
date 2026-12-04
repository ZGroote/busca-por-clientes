# Protocolo de Segmento — Imobiliárias (`imobiliarias`)

- **Slug em `config/segmentos.toml`:** `imobiliarias` (`relevancia = "media"`, `operacao = "presencial"`)
- **CNAEs cobertos:** `6821801`, `6821802` (`config/segmentos.toml`, v3)
- **Data de acesso às fontes:** 2026-12-03 (**lido** apenas nas URLs específicas da §5; padrões de plataformas da §3 **não testados** contra sites reais de empresas, conforme regra 14 do `AGENTS.md` — a F3-01 só afirma o que efetivamente casar no HTML).

---

## 1. Canais digitais que importam *(hipótese, sem fonte pública específica aberta)*

| Canal | Importância | Papel no segmento |
|---|---|---|
| **Site próprio (portal de imóveis)** | Alta | Principal ativo de busca orgânica (SEO local por bairro/tipo/finalidade), catálogo de venda/locação e captura de leads. |
| **Portais imobiliários (marketplaces)** | Alta | Distribuição de carteira (ZAP Imóveis, VivaReal, OLX, Imovelweb, Chaves na Mão) via integração XML do CRM. |
| **WhatsApp comercial** | Alta | Atendimento rápido de interessados em imóveis específicos e agendamento de visitas. |
| **Google Business** | Média/Alta | Busca local pela imobiliária, endereço físico e avaliações. |
| **Instagram / YouTube** | Média | Vídeos de imóveis, lançamentos e tours rápidos. |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Busca filtrada de imóveis no site próprio** (finalidade venda/locação, bairro, tipo, faixa de preço, dormitórios).
2. **CRM imobiliário integrado ao site** (URLs amigáveis para SEO e atualização sincronizada com portais).
3. **Visualização interativa / Tour virtual 360°** e galeria de mídia estruturada (citado explicitamente no §10 do brief).
4. **Agendamento de visita / captura de lead por imóvel** (formulário ou WhatsApp contextualizado com código do imóvel).
5. **Área do cliente / locatário** (2ª via de boleto, extrato de locação) + HTTPS válido e performance mobile.

---

## 3. Sinais observáveis no site (padrões técnicos para F3-01)

| Funcionalidade / Canal | Sinal observável no HTML/DOM | Padrão técnico concreto (regex / seletor / domínio) |
|---|---|---|
| **Plataforma / CRM imobiliário BR** | Scripts, CDNs, links ou rodapé | `kenlo.com.br` / `ingaia.com.br` / `cdn.ingaia.com.br`; `jetimob.com` / `s01.jetimgs.com`; `vistasoft.com.br` / `cdn.vistahost.com.br`; `imoview.com.br`; `superlogica.net` (locação); `universalsoftware.com.br`; `arboimoveis.com.br`; `imovirtual` / `tecimob.com.br` |
| **Busca filtrada de imóveis** | Formulário de filtro e rotas SEO | `<form>` com `select`/`input` contendo `(finalidade|alugar|comprar|bairro|quartos|dormitorios|tipo_imovel)` ou links `/imoveis/`, `/imovel/`, `/venda/`, `/locacao/` |
| **Tour virtual 360° / Visualização interativa** | `iframe` ou script de tour virtual | `iframe[src]` ou `a[href]` contendo `my.matterport.com`, `kuula.co`, `banibconecta.com`, `tourmkr.com`, `360`, `tour-virtual` |
| **Área do cliente / 2ª via boleto** | Link para portal do locatário/proprietário | `a[href]` contendo `superlogica.net`, `area-do-cliente`, `portal-do-cliente`, `segunda-via`, `locatario` |
| **WhatsApp contextualizado** | Link direto com texto pré-preenchido | `href` contendo `wa.me/` ou `api.whatsapp.com/send` (especialmente com `?text=` referenciando imóvel/código) |
| **Identidade e registro** | Schema.org / CRECI no rodapé | JSON-LD `"@type": "RealEstateAgent"` ou `"RealEstateListing"`; texto no rodapé contendo regex `CRECI[\s:\-]*[A-Z0-9\-\.]+` |

---

## 4. Lacunas que viram oportunidades (§10 — hipóteses verificáveis)

- **Hipótese 1 (sem visualização interativa — §10 do brief):** Imobiliária com site próprio ativo, mas sem tour virtual 360° ou visualização interativa dos imóveis localizada → oportunidade potencial de recursos visuais interativos para qualificar visitas.
- **Hipótese 2 (site sem busca filtrada / SEO local):** Site institucional genérico sem motor de busca por bairro/tipo/finalidade localizado → oportunidade potencial de portal imobiliário integrado a CRM.
- **Hipótese 3 (sem autoatendimento de locação):** Imobiliária que opera locação sem área do cliente/2ª via online localizada → oportunidade potencial de portal de autoatendimento para locatários e proprietários.

*(Todas as lacunas são hipóteses a validar no piloto; não inferir faturamento ou intenção de compra.)*

---

## 5. Fontes públicas (acesso em 2026-12-03)

- **Classificação de CNAEs do segmento (`config/segmentos.toml`, v3 — lido):** URLs oficiais IBGE/CONCLA para `6821801` e `6821802` (ex.: https://servicodados.ibge.gov.br/api/v2/cnae/subclasses/6821801 — *"CORRETAGEM NA COMPRA E VENDA E AVALIAÇÃO DE IMÓVEIS"*).
- **Brief do projeto (`docs/brief/01-prompt-original.md`, §10 — lido em 2026-12-03):** *"Imobiliária sem visualização interativa dos imóveis."*
- **WhatsApp Click-to-Chat (`wa.me` — lido, HTTP 200 em 2026-12-03):** https://faq.whatsapp.com/5913398998672934 — título: *"Como usar o recurso de conversa em um clique | Central de Ajuda do WhatsApp"*.
- **Schema.org `RealEstateAgent` (lido, HTTP 200 em 2026-12-03):** https://schema.org/RealEstateAgent — trecho literal da meta description: *"Schema.org Type: RealEstateAgent - A real-estate agent."*
- **Estudo ou página específica pública que quantifique a importância dos canais digitais em imobiliárias:** `não localizado` *(a priorização da §1 é registrada como hipótese, sem fonte pública específica aberta)*.
- **Domínios de scripts/CDNs de CRMs imobiliários e plataformas de tour virtual (§3):** `não testado` em sites reais nesta etapa.

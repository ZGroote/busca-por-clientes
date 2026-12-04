# Protocolo de Segmento — Indústrias (`industrias`)

- **Slug em `config/segmentos.toml`:** `não localizado` como chave própria em `config/segmentos.toml` (v3); listado explicitamente no brief §8 e §10 (`docs/brief/01-prompt-original.md`). *Nota para consolidação: caso entre em `config/segmentos.toml`, corresponderá às divisões CNAE de Indústrias de Transformação (Seção C, 10–33).*
- **Data de acesso às fontes:** 2026-12-03 (**lido** apenas nas URLs específicas da §5; padrões de plataformas da §3 **não testados** contra sites reais de empresas, conforme regra 14 do `AGENTS.md` — a F3-01 só afirma o que efetivamente casar no HTML).

---

## 1. Canais digitais que importam *(hipótese, sem fonte pública específica aberta)*

| Canal | Importância | Papel no segmento |
|---|---|---|
| **Site institucional / técnico próprio** | Alta | Principal canal B2B: apresentação de linha produtiva, especificações técnicas, certificações (ex.: ISO) e captação de cotações (RFQ). |
| **LinkedIn** | Média/Alta | Relacionamento B2B, credibilidade institucional e prospecção corporativa. |
| **WhatsApp comercial / E-mail corporativo** | Alta | Contato direto com setor comercial/engenharia para cotações e envio de desenhos técnicos. |
| **Google Business** | Média | Localização da planta industrial, rotas de carga/descarga e contato comercial. |
| **Portal B2B / Catálogo de distribuidores** | Média | Autoatendimento para pedidos recorrentes de distribuidores e clientes corporativos (quando aplicável). |
| **Instagram / Marketplaces B2C** | Baixa/Média | Relevante apenas para indústrias com linha de bens de consumo ou venda direta ao consumidor (D2C). |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Catálogo técnico digital estruturado e acessível** (produtos com especificações, dimensões, normas, fichas técnicas e busca — citado explicitamente no §10 do brief).
2. **Formulário estruturado de cotação B2B (RFQ)** (com campos de empresa/CNPJ, quantidade, aplicação ou anexo de desenho/especificação).
3. **Documentação técnica disponível para download** (datasheets, manuais, certificados ISO/INMETRO, arquivos CAD/3D quando aplicável).
4. **Portal B2B / Área do representante ou cliente** (pedidos recorrentes, 2ª via, rastreamento).
5. **Presença multilíngue** (quando exportadora) + HTTPS válido, responsividade mobile e domínio corporativo próprio.

---

## 3. Sinais observáveis no site (padrões técnicos para F3-01)

| Funcionalidade / Canal | Sinal observável no HTML/DOM | Padrão técnico concreto (regex / seletor / domínio) |
|---|---|---|
| **Catálogo técnico / Produtos** | Rotas estruturadas e fichas técnicas | `a[href]` contendo `/produtos`, `/catalogo`, `/linhas`, `/solucoes`, `/especificacoes`, `/ficha-tecnica`, `/datasheet` |
| **Downloads técnicos (PDF/CAD)** | Links para documentos técnicos | `a[href$=".pdf"]`, `a[href$=".dwg"]`, `a[href$=".step"]`, `a[href$=".stp"]`, `a[href$=".igs"]` |
| **Formulário de cotação B2B (RFQ)** | `<form>` com campos corporativos | `<form>` contendo `input`/`textarea` com `name`/`id`/`placeholder` combinando `(cnpj|empresa|razao|cotacao|orcamento|quantidade|especificacao)` ou `input[type="file"]` |
| **Portal B2B / Área do cliente** | Links de acesso restrito B2B | `a[href]` contendo `portal`, `b2b`, `representante`, `distribuidor`, `area-do-cliente`, `meuspedidos.com.br`, `mercos.com` |
| **Certificações publicadas** | Selos ou menções textuais | Texto/imagens (`alt`/`src`) contendo `ISO 9001`, `ISO 14001`, `INMETRO`, `ANVISA`, `ABNT` |
| **Canais corporativos** | LinkedIn e WhatsApp | `a[href*="linkedin.com/company/"]`, `a[href*="wa.me/"]`, `a[href*="api.whatsapp.com/send"]` |
| **Identidade estruturada** | Schema.org JSON-LD | `"@type": "Organization"`, `"Corporation"`, `"Manufacturer"`, `"Product"` |

---

## 4. Lacunas que viram oportunidades (§10 — hipóteses verificáveis)

- **Hipótese 1 (catálogo técnico pouco acessível — §10 do brief):** Indústria com site institucional ativo, mas sem catálogo técnico estruturado (ou apenas texto genérico / PDF único pesado sem busca) → oportunidade potencial de catálogo técnico digital pesquisável com fichas por produto.
- **Hipótese 2 (captação B2B sem formulário de cotação):** Site sem formulário estruturado de cotação (RFQ) ou sem indicação clara de canal comercial → oportunidade potencial de fluxo digital de solicitação de orçamento B2B.
- **Hipótese 3 (infraestrutura web defasada):** Site sem HTTPS, não responsivo em mobile ou sem links para documentação/certificações → oportunidade potencial de modernização do site institucional B2B.

*(Todas as lacunas são hipóteses a validar no piloto; não inferir faturamento, capacidade de investimento ou intenção de compra.)*

---

## 5. Fontes públicas (acesso em 2026-12-03)

- **Brief do projeto (`docs/brief/01-prompt-original.md`, §8 e §10 — lido em 2026-12-03):** *"Indústria com catálogo técnico pouco acessível."*
- **WhatsApp Click-to-Chat (`wa.me` — lido, HTTP 200 em 2026-12-03):** https://faq.whatsapp.com/5913398998672934 — título: *"Como usar o recurso de conversa em um clique | Central de Ajuda do WhatsApp"*.
- **Schema.org `Organization` (lido, HTTP 200 em 2026-12-03):** https://schema.org/Organization — trecho literal da meta description: *"Schema.org Type: Organization - An organization such as a school, NGO, corporation, club, etc."*
- **Estudo ou página específica pública que quantifique a importância dos canais digitais em indústrias B2B:** `não localizado` *(a priorização da §1 é registrada como hipótese, sem fonte pública específica aberta)*.
- **Domínios de portais B2B e padrões de formulários/downloads técnicos (§3):** `não testado` em sites reais nesta etapa.

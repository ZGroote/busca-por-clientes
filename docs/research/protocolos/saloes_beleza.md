# Protocolo de Segmento — `saloes_beleza` (Salões de Beleza e Estética)

Alinhado a `config/segmentos.toml` (`saloes_beleza`: CNAEs `9602501`, `9602502`).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **Instagram** | Crítico | Vitrine visual (antes/depois, portfólio, Reels) e link de agendamento na bio |
| **WhatsApp Business** | Crítico | Triagem rápida de horários, envio de tabela de serviços e confirmação/lembrete |
| **Google Business Profile** | Crítico | Descoberta local ("salão perto de mim"), avaliações, endereço e botão de reserva |
| **App/Plataforma de agendamento** | Alto | Autoatendimento 24/7 com escolha de profissional, serviço e horário (ex.: Trinks, Avec, Booksy, Fresha, Belle Software) |
| **Site próprio** | Médio | Consolidação de marca, tabela de serviços/preços, SEO local e centralização do widget de agendamento |
| **Marketplace** | Baixo | Aplicável apenas quando há revenda estruturada de cosméticos |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online 24/7** com escolha de profissional e horário em tempo real (sem depender de resposta manual).
2. **Tabela/catálogo de serviços** publicado (procedimentos, duração estimada e/ou faixa de preço).
3. **Atendimento direto via WhatsApp** acessível com um clique no site.
4. **Integração com redes sociais e mapa** (links para Instagram e endereço/Google Maps).
5. **Identificação estruturada de negócio local** (JSON-LD `BeautySalon` / `HairSalon`, HTTPS e viewport mobile).

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Agendamento online (terceiros)** | `href`, `iframe[src]` ou `script[src]` contendo domínios: `trinks.com`, `avec.app`, `booksy.com`, `fresha.com`, `bellesoftware.com.br`, `agendar.io`, `calendly.com`, `setmore.com`, `app.gendo.com.br` |
| **Agendamento próprio** | `<form>` ou `<a href>` cujo `action`/`href` contenha `/agend`, `/reservar`, `/horarios`, `/marcar` |
| **WhatsApp** | `a[href]` com `wa.me/`, `api.whatsapp.com/send`, `web.whatsapp.com` ou `whatsapp://` |
| **Instagram** | `a[href]` contendo `instagram.com/` |
| **Tabela/catálogo de serviços** | Links ou seções com `/servicos`, `/procedimentos`, `/precos`, `/tabela` ou presença de `schema.org/Service` / `OfferCatalog` |
| **Dados estruturados locais** | `<script type="application/ld+json">` com `"@type": "BeautySalon"` ou `"HairSalon"` ou `"LocalBusiness"` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, ausência de erro HTTP 4xx/5xx |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Sem agendamento online detectado (apenas telefone ou WhatsApp manual):** *Hipótese:* o estabelecimento pode perder agendamentos fora do horário comercial ou sobrecarregar o atendimento durante procedimentos. *Verificação:* ausência de domínios de agendamento e de formulário `/agend*` no site.
- **Site ausente ou quebrado (HTTP 4xx/5xx / sem HTTPS / sem viewport mobile):** *Hipótese:* clientes que buscam no Google por procedimento + bairro não encontram página confiável para consultar serviços. *Verificação:* status HTTP, certificado TLS e tag `meta[name="viewport"]`.
- **Ausência de lista de serviços/procedimentos no site:** *Hipótese:* o cliente precisa perguntar manualmente quais serviços o salão oferece, aumentando atrito antes da marcação. *Verificação:* ausência de rotas/seções de serviços e de JSON-LD `Service`.
- **Sem link direto para WhatsApp ou Instagram no site:** *Hipótese:* o tráfego que chega ao site não tem rota rápida para ver portfólio visual ou iniciar contato. *Verificação:* ausência de `wa.me` / `api.whatsapp.com` e `instagram.com` nos `href`.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (Sebrae, Trinks, setor de beleza):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`BeautySalon` / `HairSalon`):** https://schema.org/BeautySalon e https://schema.org/HairSalon (URL canônica de especificação; não aberta diretamente neste ambiente — `não testado`).
- **Domínios de plataformas de agendamento listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

# Protocolo de Segmento — `barbearias` (Barbearias)

Alinhado a `config/segmentos.toml` (`barbearias`: derivado de CNAE `9602501` por nome `BARBEAR` / `BARBER`).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **App/Plataforma de agendamento** | Crítico | Público de alta recorrência (corte/barba quinzenal ou mensal) valoriza marcar em segundos sem ligar |
| **Instagram** | Crítico | Portfólio de cortes, ambiente da barbearia e link de agendamento na bio |
| **WhatsApp Business** | Crítico | Dúvidas rápidas, envio automático do link de agenda e lembretes |
| **Google Business Profile** | Crítico | Busca local ("barbearia perto de mim"), avaliações, horário de funcionamento e rota |
| **Site próprio** | Médio | Página rápida com serviços, clubes/planos de assinatura e botão de agendamento |
| **Marketplace** | Baixo | Apenas quando há venda de linha própria de cosméticos masculinos |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online self-service** com escolha de barbeiro e horário (ex.: Booksy, Trinks, AppBarber, BarberApp, Fresha, Avec).
2. **Clube de assinatura / planos recorrentes** divulgados (ex.: corte ilimitado mensal).
3. **Lista de serviços e preços** clara e acessível no celular.
4. **Botão direto de WhatsApp** e link para Instagram/Google Maps.
5. **Estrutura web básica funcional** (HTTPS, responsivo para mobile, JSON-LD `BarberShop` / `LocalBusiness`).

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Agendamento online (terceiros)** | `href`, `iframe[src]` ou `script[src]` contendo: `appbarber.com.br`, `sites.appbarber.com.br`, `booksy.com`, `trinks.com`, `fresha.com`, `avec.app`, `barberapp.com.br`, `cashbarber.com.br`, `calendly.com` |
| **Agendamento próprio** | `<form>` ou `<a href>` com `/agend`, `/horarios`, `/reservar`, `/marcar` |
| **Clube / planos recorrentes** | Links ou seções com `/clube`, `/planos`, `/assinatura` |
| **WhatsApp** | `a[href]` com `wa.me/`, `api.whatsapp.com/send`, `web.whatsapp.com` |
| **Instagram** | `a[href]` contendo `instagram.com/` |
| **Dados estruturados locais** | `<script type="application/ld+json">` com `"@type": "BarberShop"` ou `"LocalBusiness"` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, resposta HTTP 200 |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Ausência de agendamento online:** *Hipótese:* barbearias que agendam apenas por telefone ou WhatsApp manual enfrentam interrupções no atendimento e perda de marcações noturnas. *Verificação:* ausência de domínios de agendamento e de rotas `/agend*` no site.
- **Site inexistente ou não responsivo em celular:** *Hipótese:* como a maior parte das buscas locais por barbearia ocorre no celular, um site sem `viewport` ou fora do ar reduz a conversão de novos clientes. *Verificação:* HTTP 4xx/5xx ou ausência de `meta[name="viewport"]`.
- **Sem exposição de serviços/planos ou canal de contato direto:** *Hipótese:* o cliente em busca de recorrência não identifica rapidamente serviços, preços ou botão de WhatsApp. *Verificação:* ausência de links `wa.me`/`api.whatsapp.com` e de seções `/servicos` ou `/planos`.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (Sebrae, Trinks, setor de barbearias):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`BarberShop`):** https://schema.org/BarberShop (URL canônica de especificação; conferida em 2026-12-03: HTTP 404, o tipo não existe no schema.org; usar `HairSalon`).
- **Domínios de plataformas de agendamento listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

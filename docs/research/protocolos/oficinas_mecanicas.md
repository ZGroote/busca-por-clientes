# Protocolo de Segmento — Oficinas Mecânicas e Auto Center (`oficinas_mecanicas`)

- **Slug em `config/segmentos.toml`:** `oficinas_mecanicas` (`relevancia = "media"`, `operacao = "presencial"`)
- **CNAEs cobertos:** `4520001` a `4520007`, `4543900`, `4530703` (`config/segmentos.toml`, v3)
- **Data de acesso às fontes:** 2026-12-03 (**lido** apenas nas URLs específicas da §5; padrões de plataformas da §3 **não testados** contra sites reais de empresas, conforme regra 14 do `AGENTS.md` — a F3-01 só afirma o que efetivamente casar no HTML).

---

## 1. Canais digitais que importam *(hipótese, sem fonte pública específica aberta)*

| Canal | Importância | Papel no segmento |
|---|---|---|
| **Google Business (Perfil da Empresa)** | Alta | Descoberta local para emergência mecânica, revisões, endereço, horário e telefone/WhatsApp. |
| **WhatsApp comercial** | Alta | Triagem de defeito, envio de orçamento prévio, marcação de horário e aviso de retirada do veículo. |
| **Site próprio** | Média | Credibilidade técnica, lista de serviços/marcas atendidas, formulário de orçamento/agendamento e localização. |
| **Instagram / Facebook** | Média | Prova social (serviços realizados, equipamentos, dicas de manutenção preventiva). |
| **Apps de agendamento / marketplaces automotivos** | Baixa/Média | Agendamento de revisão/troca de óleo ou venda de pneus/peças (quando aplicável a auto centers). |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online de revisão/serviço** (escolha de data/horário ou pré-agendamento estruturado).
2. **Solicitação de orçamento online** (formulário estruturado com modelo/ano do veículo e serviço desejado).
3. **WhatsApp comercial integrado** (link direto `wa.me` / `api.whatsapp.com` no site).
4. **Lista clara de serviços e especialidades** (mecânica geral, funilaria, elétrica, alinhamento, motos, marcas atendidas).
5. **Presença técnica básica** (HTTPS válido, responsividade mobile, mapa/endereço estruturado).

---

## 3. Sinais observáveis no site (padrões técnicos para F3-01)

| Funcionalidade / Canal | Sinal observável no HTML/DOM | Padrão técnico concreto (regex / seletor / domínio) |
|---|---|---|
| **WhatsApp comercial** | Link clicável ou widget de WhatsApp | `href` contendo `wa.me/`, `api.whatsapp.com/send`, `web.whatsapp.com/send` ou script de widget (`widget.whats`, `getbutton.io`, `elfsight.com`) |
| **Agendamento online** | Widget ou link de agendamento externo/interno | `href` ou `iframe[src]` / `script[src]` contendo `calendly.com`, `agendor`, `setmore.com`, `simplybook`, `cal.com`, `google.com/calendar/appointments`, ou rotas `/agendamento`, `/agendar`, `/marcar-revisao` com `<form>` |
| **Orçamento online** | Formulário web dedicado a orçamento | `<form>` contendo `input`/`select`/`textarea` com `name`/`id`/`placeholder` combinando `(orcamento|placa|veiculo|modelo|ano|servico|quilometragem)` ou rota `/orcamento` |
| **Redes sociais oficiais** | Links oficiais no cabeçalho/rodapé | `a[href*="instagram.com/"]`, `a[href*="facebook.com/"]`, `a[href*="youtube.com/"]` |
| **Identidade e localização estruturada** | Schema.org / mapa embutido | JSON-LD `"@type": "AutoRepair"` ou `"AutomotiveBusiness"`, `iframe[src*="google.com/maps/embed"]`, `href` contendo `maps.google.com` ou `goo.gl/maps` |
| **Venda de peças/pneus online** | Plataforma de e-commerce (auto centers) | Scripts/meta de `nuvemshop`, `shopify`, `woocommerce`, `tray`, `vtex`, ou links `/carrinho`, `/checkout` |

---

## 4. Lacunas que viram oportunidades (§10 — hipóteses verificáveis)

- **Hipótese 1 (agendamento não automatizado):** Oficina com site próprio ativo e WhatsApp publicado, mas sem sistema ou formulário de agendamento online localizado → oportunidade potencial de implantar pré-agendamento estruturado para reduzir ociosidade de pátio e retrabalho na triagem.
- **Hipótese 2 (orçamento desestruturado):** Site institucional apenas informativo sem formulário de solicitação de orçamento (modelo/serviço) localizado → oportunidade potencial de formulário/fluxo guiado de orçamento prévio.
- **Hipótese 3 (ausência de presença web própria):** Estabelecimento ativo sem site próprio localizado ou sem HTTPS/responsividade mobile → oportunidade potencial de página institucional leve focada em busca local e conversão para WhatsApp.

*(Todas as lacunas são hipóteses a validar no piloto; não inferir faturamento ou intenção de compra.)*

---

## 5. Fontes públicas (acesso em 2026-12-03)

- **Classificação de CNAEs do segmento (`config/segmentos.toml`, v3 — lido):** URLs oficiais IBGE/CONCLA para `4520001` a `4520007`, `4543900` e `4530703` (ex.: https://servicodados.ibge.gov.br/api/v2/cnae/subclasses/4520001 — *"SERVIÇOS DE MANUTENÇÃO E REPARAÇÃO MECÂNICA DE VEÍCULOS AUTOMOTORES"*).
- **WhatsApp Click-to-Chat (`wa.me` — lido, HTTP 200 em 2026-12-03):** https://faq.whatsapp.com/5913398998672934 — título: *"Como usar o recurso de conversa em um clique | Central de Ajuda do WhatsApp"*.
- **Schema.org `AutoRepair` (lido, HTTP 200 em 2026-12-03):** https://schema.org/AutoRepair — tipo oficial Schema.org para oficinas mecânicas (sinal JSON-LD na §3).
- **Estudo ou página específica pública que quantifique a importância dos canais digitais em oficinas mecânicas:** `não localizado` *(a priorização da §1 é registrada como hipótese, sem fonte pública específica aberta)*.
- **Domínios de scripts/widgets de agendamento e e-commerce (§3):** `não testado` em sites reais nesta etapa.

# Protocolo de Segmento — `pet_shops` (Pet Shops e Clínicas Veterinárias)

Alinhado a `config/segmentos.toml` (`pet_shops`: CNAEs `4789004`, `7500100`, `9609207`, `9609208`, `4771704` — varejo pet, veterinária, hospedagem, banho e tosa, medicamentos veterinários).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **WhatsApp Business** | Crítico | Canal principal para pedidos rápidos de ração/medicamentos, orçamento e agendamento de banho e tosa ou consulta |
| **Google Business Profile** | Crítico | Descoberta local (especialmente em urgências veterinárias e "pet shop perto de mim"), horário de plantão/24h e rota |
| **Instagram** | Alto | Vitrine de banho e tosa, estrutura clínica, adoção/dicas e promoções locais |
| **Site próprio / Loja virtual** | Alto | E-commerce ou catálogo de rações/produtos com entrega local ("compre e retire"), informações de serviços veterinários e agendamento |
| **App/Plataforma de agendamento pet** | Médio–Alto | Agendamento 24/7 de banho e tosa, pacotes recorrentes e consultas (ex.: SimplesPet, NuvemVet, VetSoft, Appet.tosa, PetControl) |
| **Apps de delivery / Marketplace** | Médio | Venda de ração e acessórios com entrega rápida (ex.: iFood Pet, Rappi, Mercado Livre) |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online** para banho e tosa e/ou consultas veterinárias.
2. **E-commerce ou catálogo online** de rações, acessórios e medicamentos (com opção de entrega local ou retirada na loja).
3. **Informação clara de serviços veterinários e plantão** (horário de funcionamento, especialidades, exames, emergência 24h quando houver).
4. **Atendimento direto via WhatsApp** e telefone clicável (`tel:`) para urgências e pedidos rápidos.
5. **Base técnica saudável**: HTTPS, layout responsivo para celular e JSON-LD `PetStore` / `VeterinaryCare`.

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Agendamento pet/vet (terceiros)** | `href`, `iframe[src]` ou `script[src]` contendo: `simplespet.com.br`, `nuvemvet.com`, `vetsoft.com.br`, `appettosa.com.br`, `nave.vet`, `petcontrol.com.br`, `simplesvet.com`, `calendly.com` |
| **Agendamento próprio** | `<form>` ou `<a href>` com `/agend`, `/banho-e-tosa`, `/consulta`, `/veterinario` |
| **E-commerce / catálogo online** | Scripts/metas de plataformas de loja: `nuvemshop`, `tiendanube`, `shopify`, `vtex`, `tray.com.br`, `lojaintegrada.com.br`, `woocommerce`, `wp-content/plugins/woocommerce`, ou rotas `/loja`, `/produtos`, `/catalogo`, `/carrinho`, `/cart` |
| **Delivery / Marketplace** | `a[href]` contendo `ifood.com.br`, `rappi.com.br`, `mercadolivre.com.br` |
| **WhatsApp e telefone** | `a[href]` com `wa.me/`, `api.whatsapp.com/send` e `tel:` |
| **Instagram** | `a[href]` contendo `instagram.com/` |
| **Dados estruturados locais** | `<script type="application/ld+json">` com `"@type": "PetStore"`, `"VeterinaryCare"` ou `"LocalBusiness"` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, HTTP 200 |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Pet shop sem catálogo online nem link de pedido/WhatsApp estruturado:** *Hipótese:* tutores que precisam repor ração ou medicamentos com urgência tendem a comprar em grandes redes ou concorrentes com pedido online rápido. *Verificação:* ausência de plataforma de e-commerce, rotas `/produtos`/`/loja` e link `wa.me`.
- **Banho e tosa ou veterinária sem agendamento online:** *Hipótese:* o agendamento apenas por telefone/WhatsApp manual limita marcações fora do horário comercial e dificulta pacotes recorrentes. *Verificação:* ausência de domínios de agendamento pet/vet e de formulário `/agend*`.
- **Clínica veterinária sem telefone clicável (`tel:`) ou horário claro em página mobile:** *Hipótese:* em situações de emergência veterinária no celular, a falta de `tel:` ou de página responsiva dificulta o contato imediato. *Verificação:* ausência de `a[href^="tel:"]` ou de `meta[name="viewport"]`.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (Sebrae, ABINPET, Appet.tosa, Nave.vet):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`PetStore` / `VeterinaryCare`):** https://schema.org/PetStore e https://schema.org/VeterinaryCare (URLs canônicas de especificação; não abertas diretamente neste ambiente — `não testado`).
- **Domínios de plataformas pet/e-commerce listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

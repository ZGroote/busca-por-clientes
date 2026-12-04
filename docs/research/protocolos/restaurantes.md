# Protocolo de Segmento — Restaurantes e Lanchonetes

- **Segmentos em `config/segmentos.toml`:** `restaurantes`, `lanchonetes`
- **Escopo metodológico:** pesquisa documental em fontes públicas. Páginas da seção 5 foram **lidas** via HTTP GET em `2026-12-03`; domínios de plataformas e padrões da seção 3 **não foram testados** contra sites reais (a F3-01 só afirma o que casar no HTML). Nenhum dado de empresa foi consultado.

## 1. Canais digitais relevantes

| Canal | Relevância | Papel no segmento |
|---|---|---|
| Google Business Profile (Google Maps) | Alta | Descoberta local por proximidade, horário, avaliações e link para cardápio/pedido. |
| WhatsApp Business | Alta | Canal direto de pedido, reserva e relacionamento sem comissão de marketplace. |
| Instagram | Alta | Vitrine visual de pratos/lanches e ponte ("link na bio") para cardápio digital ou WhatsApp. |
| Apps de delivery (iFood, Aiqfome, Rappi) | Alta | Aquisição de novos clientes e logística de entrega, especialmente em lanchonetes e delivery noturno. |
| Site próprio / cardápio digital web | Média–Alta | Canal próprio de pedido direto (menor taxa que marketplace), SEO local e centralização de links. |

## 2. Funcionalidades que indicam maturidade digital

1. **Cardápio digital interativo** (navegável no celular, com preços e itens atualizáveis — não apenas PDF estático ou foto).
2. **Pedido on-line direto** (carrinho/checkout próprio ou integração com plataforma de delivery próprio, ex.: Anota AI, Cardápio Web, Goomer, Delivery Direto, MenuDino, Neemo).
3. **Atendimento/pedido via WhatsApp** com link direto (`wa.me` / `api.whatsapp.com`) acessível na página inicial.
4. **Integração com apps de delivery** (link explícito para loja no iFood/Aiqfome/Rappi quando opera nesses canais).
5. **Reserva de mesa on-line** (mais relevante em `restaurantes` do que em `lanchonetes`, ex.: Get In, Tagme, TheFork).
6. **Dados estruturados locais** (`schema.org/Restaurant` ou `FoodEstablishment` com `hasMenu`, `openingHours`, `telephone`).

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto no HTML/DOM |
|---|---|
| WhatsApp direto | `a[href*="wa.me/"]`, `a[href*="api.whatsapp.com/send"]`, `a[href*="web.whatsapp.com"]` |
| Instagram | `a[href*="instagram.com/"]` |
| Cardápio / pedido direto (plataformas) | `href` ou `script[src]` / `iframe[src]` contendo domínios: `pedido.anota.ai`, `anota.ai`, `cardapioweb.com`, `goomer.app`, `deliverydireto.com.br`, `menudino.com`, `neemo.com.br`, `ola.click`, `instadelivery.com.br`, `saipos.com` |
| Cardápio estático (PDF) | `a[href$=".pdf"]` cujo texto/URL contenha `cardapio`, `menu` |
| Delivery em marketplace | `a[href*="ifood.com.br/delivery/"]`, `a[href*="aiqfome.com/"]`, `a[href*="rappi.com.br/"]` |
| Reserva on-line | `href` ou `iframe[src]` com `getinapp.com.br`, `tagme.com.br`, `thefork.com.br`, `opentable.com` |
| Dados estruturados | `script[type="application/ld+json"]` com `@type` em `["Restaurant", "FastFoodRestaurant", "FoodEstablishment"]` e chaves `hasMenu`, `acceptsReservations`, `openingHoursSpecification` |
| Analytics / mídia paga | `script[src*="googletagmanager.com"]`, `script[src*="connect.facebook.net"]` (Meta Pixel) |

*Nota:* quando o estabelecimento usa apenas agregador de links (`linktr.ee`, `bio.site`, `beacons.ai`), a detecção depende de seguir o `href` de saída da página agregadora.

## 4. Lacunas que viram oportunidades (hipóteses verificáveis)

- **Ausência de canal de pedido próprio (`href` só de marketplace ou inexistente):** hipótese de dependência de comissões de aplicativos de delivery, verificável conferindo se o site/bio direciona apenas para iFood/Aiqfome sem link de cardápio próprio ou WhatsApp.
- **Cardápio apenas em PDF ou ausente no site:** hipótese de fricção em dispositivos móveis e dificuldade de atualização de preços/itens, verificável pela presença exclusiva de `a[href$=".pdf"]` ou ausência de links de cardápio.
- **Site sem link clicável de WhatsApp (`wa.me`):** hipótese de perda de conversão direta em visitas móveis, verificável pela ausência de `href` para WhatsApp no HTML.
- **Ausência de `schema.org` (`Restaurant`/`FoodEstablishment`):** hipótese de menor visibilidade em buscas locais estruturadas, verificável inspecionando `script[type="application/ld+json"]`.

## 5. Fontes públicas (acesso em 2026-12-03)

- **Agência Sebrae de Notícias (lido via HTTP GET 200 em `2026-12-03`):** <https://agenciasebrae.com.br/cultura-empreendedora/abrasel-e-sebrae-oferecem-solucoes-gratuitas-para-empresarios/> — Título: *"Abrasel e Sebrae oferecem soluções gratuitas para empresários"*; trecho: *"Além do setor de bares e restaurantes, as soluções foram desenvolvidos para apoiar empreendedores de demais áreas"*. Sustenta a relevância de digitalização e capacitação setorial via Sebrae/Abrasel.
- **Schema.org — `Restaurant` (lido via HTTP GET 200 em `2026-12-03`):** <https://schema.org/Restaurant> — especificação pública do tipo `Restaurant` (`FoodEstablishment`, `hasMenu`, `acceptsReservations`). Sustenta o padrão de dados estruturados da seção 3.
- **Importância quantitativa de WhatsApp, Instagram, Google Business Profile e apps de delivery em restaurantes/lanchonetes:** `não localizado` em página específica aberta nesta rodada — importância classificada como **hipótese, sem fonte** até validação com pesquisa específica ou dados do piloto.
- **Domínios de plataformas de cardápio/delivery/reserva (seção 3):** `não testado` contra sites reais; a F3-01 só afirma o que casar no HTML coletado.

# Protocolo de Segmento — Supermercados e Mercearias

- **Segmentos em `config/segmentos.toml`:** `supermercados`, `mercearias_acougues`
- **Escopo metodológico:** pesquisa documental em fontes públicas. Páginas da seção 5 foram **lidas** via HTTP GET em `2026-12-03`; domínios de plataformas e padrões da seção 3 **não foram testados** contra sites reais (a F3-01 só afirma o que casar no HTML). Nenhum dado de empresa foi consultado.

## 1. Canais digitais relevantes

| Canal | Relevância | Papel no segmento |
|---|---|---|
| Google Business Profile (Google Maps) | Alta | Descoberta de loja próxima, horário de funcionamento, rotas e avaliações. |
| WhatsApp Business | Alta | Envio de listas de compras, divulgação de encarte digital de ofertas e atendimento de bairro (especialmente em `mercearias_acougues`). |
| Site próprio / e-commerce alimentar | Alta (`supermercados`) / Média (`mercearias_acougues`) | Publicação de encarte digital, clube de ofertas e compra on-line com entrega ou retirada em loja. |
| Instagram / Facebook | Média–Alta | Divulgação semanal de ofertas (hortifrúti, açougue, fim de semana) e campanhas locais. |
| Apps de delivery / marketplace (iFood Mercado, Rappi) | Média | Entrega expressa de compras de reposição sem precisar estruturar logística própria completa. |

## 2. Funcionalidades que indicam maturidade digital

1. **Encarte / tabloide digital atualizado** (página dedicada de ofertas, carrossel clicável ou PDF/embed interativo).
2. **E-commerce próprio ou plataforma de supermercado on-line** (carrinho de compras, busca de produtos, entrega ou retirada — ex.: Instabuy, VipCommerce, VTEX, Mercafácil, Supermercado Now/Osperi).
3. **Clube de descontos / fidelidade digital** (cadastro de CPF/app próprio para ofertas personalizadas).
4. **Canal de WhatsApp para ofertas e pedidos** (link para grupo/lista de ofertas ou atendimento direto).
5. **Dados estruturados locais** (`schema.org/GroceryStore` ou `Supermarket`).

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto no HTML/DOM |
|---|---|
| Plataformas de e-commerce supermercadista | `href`, `script[src]` ou `meta` contendo `instabuy.com.br`, `vipcommerce.com.br`, `vteximg.com.br`, `vtexcommercestable.com.br`, `mercafacil.com`, `sitemercado.com.br`, `supermercadonow.com`, `osperi.com` |
| E-commerce genérico | `script[src]` / `meta[name="generator"]` com `woocommerce`, `shopify`, `nuvemshop`, `tray.com.br`, `magento` |
| Encarte / tabloide digital | `a[href]` contendo `encarte`, `tabloide`, `ofertas`, `jornal`, `folheto`; ou `iframe[src]` de visualizadores (`issuu.com`, `flipsnack.com`, `calameo.com`, `anyflip.com`) |
| Clube de descontos / app próprio | `a[href*="play.google.com/store/apps"]`, `a[href*="apps.apple.com"]` ou links com `clube`, `fidelidade` |
| WhatsApp (ofertas / pedidos) | `a[href*="wa.me/"]`, `a[href*="api.whatsapp.com/send"]`, `a[href*="chat.whatsapp.com/"]` |
| Marketplace de mercado | `a[href*="ifood.com.br/delivery/"]`, `a[href*="rappi.com.br/"]` |
| Dados estruturados | `script[type="application/ld+json"]` com `@type` em `["GroceryStore", "Supermarket", "Store"]` |

## 4. Lacunas que viram oportunidades (hipóteses verificáveis)

- **Site institucional sem encarte digital acessível:** hipótese de subaproveitamento do principal gatilho de visita do varejo alimentar (ofertas semanais), verificável pela ausência de links/seções de `ofertas`/`encarte`/`tabloide`.
- **Ausência de canal de pedido digital (nem e-commerce, nem WhatsApp, nem marketplace):** hipótese de operação 100% presencial sem captura de compras de reposição por proximidade, verificável pela ausência combinada dos padrões de e-commerce, WhatsApp e delivery.
- **Ausência de link para lista/atendimento via WhatsApp em `mercearias_acougues`:** hipótese de perda de conveniência para pedidos recorrentes de vizinhança, verificável pela ausência de `wa.me`/`chat.whatsapp.com`.
- **Ausência de `schema.org` (`GroceryStore`/`Supermarket`):** hipótese de menor visibilidade em buscas locais por horário e localização, verificável em `application/ld+json`.

## 5. Fontes públicas (acesso em 2026-12-03)

- **Schema.org — `GroceryStore` (lido via HTTP GET 200 em `2026-12-03`):** <https://schema.org/GroceryStore> — Título: *"GroceryStore - Schema.org Type"*. Sustenta o padrão de dados estruturados da seção 3.
- **ABRAS — Clipping Tecnologia (lido via HTTP GET 200 em `2026-12-03`):** <https://www.abras.com.br/clipping/tecnologia> — página de índice (*"Clipping » Tecnologia | ABRAS"*), não é artigo específico sobre encarte digital ou WhatsApp.
- **Importância de encarte digital, WhatsApp, e-commerce alimentar, clube de descontos e apps de delivery em supermercados e mercearias:** `não localizado` em artigo específico aberto nesta rodada — importância classificada como **hipótese, sem fonte**.
- **Domínios de plataformas de e-commerce supermercadista e visualizadores de encarte (seção 3):** `não testado` contra sites reais; a F3-01 só afirma o que casar no HTML coletado.

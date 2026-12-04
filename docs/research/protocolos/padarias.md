# Protocolo de Segmento — Padarias

- **Segmento em `config/segmentos.toml`:** `padarias`
- **Escopo metodológico:** pesquisa documental em fontes públicas. Páginas da seção 5 foram **lidas** via HTTP GET em `2026-12-03`; domínios de plataformas e padrões da seção 3 **não foram testados** contra sites reais (a F3-01 só afirma o que casar no HTML). Nenhum dado de empresa foi consultado.

## 1. Canais digitais relevantes

| Canal | Relevância | Papel no segmento |
|---|---|---|
| Google Business Profile (Google Maps) | Alta | Busca por proximidade, horário de abertura (cedo/fins de semana) e telefone. |
| WhatsApp Business | Alta | Principal canal direto para pedidos recorrentes (pão, frios, café) e encomendas de bolos, salgados e kits. |
| Instagram | Alta | Vitrine visual de confeitaria, tortas, pães artesanais e produtos sazonais (Páscoa, Natal). |
| Apps de delivery (iFood, Aiqfome) | Média | Entrega rápida de café da manhã, lanches e itens de conveniência. |
| Site próprio / catálogo digital | Média | Exposição de cardápio de encomendas (bolos, coffee breaks, cestas) e centralização de contato. |

## 2. Funcionalidades que indicam maturidade digital

1. **Catálogo digital de encomendas** (bolos, tortas, salgados, kits de café da manhã/coffee break com fotos e especificações).
2. **Canal estruturado de pedido/encomenda** (WhatsApp Business com link direto ou cardápio digital interativo que reduz erro de anotação e apoia o planejamento de produção).
3. **Pedido/delivery on-line** (cardápio digital próprio ou integração com iFood/Aiqfome).
4. **Informações operacionais claras no site** (horário de funcionamento, endereço, telefone e canais sociais em texto/HTML indexável).
5. **Dados estruturados locais** (`schema.org/Bakery`).

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto no HTML/DOM |
|---|---|
| WhatsApp direto | `a[href*="wa.me/"]`, `a[href*="api.whatsapp.com/send"]` |
| Instagram | `a[href*="instagram.com/"]` |
| Cardápio / encomenda on-line | `href` ou `iframe[src]` para `pedido.anota.ai`, `anota.ai`, `cardapioweb.com`, `goomer.app`, `deliverydireto.com.br`, `menudino.com`, `neemo.com.br`, `ola.click`; ou formulário `<form>` em páginas com path/texto contendo `encomenda`, `orcamento`, `cardapio`, `coffee` |
| Delivery em marketplace | `a[href*="ifood.com.br/"]`, `a[href*="aiqfome.com/"]`, `a[href*="rappi.com.br/"]` |
| Loja / e-commerce próprio | `script[src]` ou `meta[name="generator"]` com `nuvemshop`, `lojaintegrada`, `shopify`, `woocommerce`, `tray.com.br` |
| Dados estruturados | `script[type="application/ld+json"]` com `@type: "Bakery"` e chaves `openingHoursSpecification`, `hasMenu`, `telephone` |

## 4. Lacunas que viram oportunidades (hipóteses verificáveis)

- **Ausência de catálogo ou fluxo de encomendas no site:** hipótese de perda de pedidos planejados (bolos, festas, datas sazonais) e retrabalho no atendimento manual, verificável pela ausência de links de catálogo/cardápio ou formulário de encomenda.
- **Ausência de link clicável de WhatsApp:** hipótese de atrito para pedidos recorrentes de vizinhança, verificável pela ausência de `a[href*="wa.me"]` ou `api.whatsapp.com`.
- **Presença apenas em marketplace sem canal direto:** hipótese de compressão de margem em itens de baixo tíquete médio, verificável quando há link para iFood/Aiqfome sem link de pedido direto ou WhatsApp.
- **Horário/endereço ausentes em dados estruturados (`Bakery`):** hipótese de menor aderência a buscas locais por horário de abertura, verificável em `application/ld+json`.

## 5. Fontes públicas (acesso em 2026-12-03)

- **Agência Sebrae de Notícias (lido via HTTP GET 200 em `2026-12-03`):** <https://agenciasebrae.com.br/cultura-empreendedora/padaria-aumenta-em-20-faturamento-com-digitalizacao-do-negocio/> — Título: *"Padaria aumenta em 20% faturamento com digitalização do negócio"*; trecho: *"Sebrae quer levar a transformação digital para outras micro e pequenas empresas do setor e estará na maior Feira de Panificação e Confeitaria do país, a Fipan"*. Sustenta a relevância da digitalização no setor de panificação.
- **ABIP — Programa ABIP pelo Brasil (lido via HTTP GET 200 em `2026-12-03`):** <https://www.abip.org.br/site/abip-pelo-brasil/> — Página oficial *"ABIP pelo Brasil – ABIP"*.
- **Schema.org — `Bakery` (lido via HTTP GET 200 em `2026-12-03`):** <https://schema.org/Bakery> — Título: *"Bakery - Schema.org Type"*. Sustenta o padrão de dados estruturados da seção 3.
- **Importância específica de WhatsApp, Instagram, Google Business Profile e apps de delivery para encomendas em padarias:** `não localizado` em página específica aberta nesta rodada — importância classificada como **hipótese, sem fonte**.
- **Domínios de plataformas de cardápio/e-commerce (seção 3):** `não testado` contra sites reais; a F3-01 só afirma o que casar no HTML coletado.

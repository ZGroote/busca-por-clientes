# Protocolo de Segmento — Farmácias

- **Segmento em `config/segmentos.toml`:** `farmacias`
- **Escopo metodológico:** pesquisa documental em fontes públicas. Páginas da seção 5 foram **lidas** via HTTP GET em `2026-12-03`; domínios de plataformas e padrões da seção 3 **não foram testados** contra sites reais (a F3-01 só afirma o que casar no HTML). Nenhum dado de empresa foi consultado.

## 1. Canais digitais relevantes

| Canal | Relevância | Papel no segmento |
|---|---|---|
| Google Business Profile (Google Maps) | Alta | Busca urgente por farmácia próxima, plantão/horário 24h, telefone e rotas. |
| WhatsApp Business | Alta | Atendimento remoto rápido, consulta de disponibilidade/preço e envio de receita médica para conferência por farmacêutico (observando limites regulatórios da Anvisa e LGPD). |
| Site próprio (`.com.br`) / e-commerce farmacêutico | Alta | Canal regulatoriamente previsto pela Anvisa RDC 44/2009 para dispensação remota vinculada à farmácia física licenciada, com catálogo de medicamentos isentos, dermocosméticos e higiene. |
| Instagram | Média | Divulgação de dermocosméticos, perfumaria, campanhas de saúde/vacinação (respeitando vedações da Anvisa RDC 96/2008 sobre propaganda de medicamentos sob prescrição). |
| Apps de delivery (iFood, Rappi) | Média | Canal logístico/entrega rápida vinculado a farmácia licenciada (tema sujeito a fiscalização sanitária e regras da Anvisa/Lei 15.357). |

## 2. Funcionalidades que indicam maturidade digital

1. **E-commerce próprio em domínio `.com.br`** com busca de produtos, carrinho e opção de entrega ou retirada em loja (*clique e retire*).
2. **Atendimento remoto via WhatsApp** com canal claro para envio de receita e contato com a loja física.
3. **Conformidade informacional visível no site (Anvisa RDC 44/2009):** razão social, CNPJ, endereço físico, telefone, nome e CRF do farmacêutico responsável, licença sanitária/AFE.
4. **Serviços farmacêuticos divulgados on-line** (ex.: manipulação de fórmulas para CNAE `4771702`, aplicação de injetáveis, testes rápidos, vacinação).
5. **Dados estruturados locais** (`schema.org/Pharmacy`).

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto no HTML/DOM |
|---|---|
| E-commerce farmacêutico / plataformas | `script[src]` ou `meta` com `vteximg.com.br`, `vtexcommercestable.com.br`, `linx.com.br`, `infracommerce`, `farmaciasapp.com.br`, `drogariapp`, `woocommerce`, `shopify`, `nuvemshop`, `tray.com.br`, `magento` |
| WhatsApp / envio de receita | `a[href*="wa.me/"]`, `a[href*="api.whatsapp.com/send"]`; ou formulário `<form>` / link com texto/path `receita`, `manipulacao`, `orcamento` |
| Sinais de conformidade sanitária (RDC 44/2009) | Texto no rodapé/página institucional contendo `CRF`, `Farmacêutico Responsável` / `RT`, `AFE`, `CNPJ`, `Anvisa` (verificável por regex no texto extraído do HTML) |
| Delivery via app | `a[href*="ifood.com.br/"]`, `a[href*="rappi.com.br/"]`, `a[href*="aiqfome.com/"]` |
| Domínio próprio brasileiro | URL canônica / host terminando em `.com.br` |
| Dados estruturados | `script[type="application/ld+json"]` com `@type: "Pharmacy"` e chaves `openingHoursSpecification`, `telephone`, `address` |

## 4. Lacunas que viram oportunidades (hipóteses verificáveis)

- **Site institucional sem canal de pedido ou envio de receita (nem e-commerce, nem WhatsApp):** hipótese de perda de demanda remota de reposição e manipulação, verificável pela ausência de plataforma de loja e de links `wa.me`/formulário de receita.
- **Ausência de informações regulatórias básicas no site (CRF / CNPJ / endereço físico):** hipótese de pendência de adequação à exposição pública prevista na RDC 44/2009 para venda remota, verificável por busca textual no rodapé/página institucional.
- **Farmácia de manipulação (`4771702`) sem fluxo digital de envio de receita/orçamento:** hipótese de fricção no principal funil do nicho de manipulação, verificável pela ausência de `<form>` de orçamento/receita ou link direto de WhatsApp.
- **Ausência de `schema.org/Pharmacy` com horários:** hipótese de menor clareza em buscas locais urgentes (ex.: farmácia aberta agora), verificável em `application/ld+json`.

## 5. Fontes públicas (acesso em 2026-12-03)

- **Anvisa — RDC nº 44, de 17 de agosto de 2009 (lido via HTTP GET 200 em `2026-12-03`):** <https://bvsms.saude.gov.br/bvs/saudelegis/anvisa/2009/rdc0044_17_08_2009.html> — Trecho literal do Art. 52: *"Art. 52. Somente farmácias e drogarias abertas ao público, com farmacêutico responsável presente durante todo o horário de funcionamento, podem realizar a dispensação de medicamentos solicitados por meio remoto, como telefone, fac-símile (fax) e internet."* Sustenta a exigência de vínculo com farmácia física licenciada e exposição de dados regulatórios na venda remota.
- **ABRAFARMA — Notícia institucional (lido via HTTP GET 200 em `2026-12-03`):** <https://www.abrafarma.com.br/noticias/abrafarma-denuncia-venda-irregular-de-medicamentos-por-marketplaces> — Título: *"Abrafarma denuncia venda irregular de medicamentos por marketplaces"*. Sustenta a sensibilidade regulatória da venda de medicamentos em marketplaces.
- **Schema.org — `Pharmacy` (lido via HTTP GET 200 em `2026-12-03`):** <https://schema.org/Pharmacy> — Título: *"Pharmacy - Schema.org Type"*. Sustenta o padrão de dados estruturados da seção 3.
- **Importância específica de Instagram, WhatsApp Business e fluxo de orçamento em farmácias de manipulação:** `não localizado` em página específica aberta nesta rodada — importância classificada como **hipótese, sem fonte**.
- **Domínios de plataformas de e-commerce farmacêutico (seção 3):** `não testado` contra sites reais; a F3-01 só afirma o que casar no HTML coletado.

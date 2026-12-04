# Protocolo de Segmento — Materiais de Construção e Móveis (`materiais_construcao`)

- **Slug em `config/segmentos.toml`:** `materiais_construcao` (`relevancia = "media"`, `operacao = "presencial"`)
  - *Nota de alinhamento:* Em `config/segmentos.toml` (v3), o slug cobre `4744001`, `4744005` e `4744099` (ferragens, ferramentas e materiais de construção). Lojas de móveis (brief §8) compartilham a mesma dinâmica de catálogo extenso + orçamento + frete regional e podem reutilizar este protocolo caso ganhem slug próprio no futuro.
- **Data de acesso às fontes:** 2026-12-03 (**lido** apenas nas URLs específicas da §5; padrões de plataformas da §3 **não testados** contra sites reais de empresas, conforme regra 14 do `AGENTS.md` — a F3-01 só afirma o que efetivamente casar no HTML).

---

## 1. Canais digitais que importam *(hipótese, sem fonte pública específica aberta)*

| Canal | Importância | Papel no segmento |
|---|---|---|
| **WhatsApp comercial** | Alta | Envio de listas de materiais/orçamentos, consulta de estoque, cálculo de frete regional e fechamento de pedido. |
| **Google Business** | Alta | Busca local por loja de material de construção/ferragens/móveis próxima, horário e telefone. |
| **Site próprio (catálogo ou e-commerce)** | Média/Alta | Consulta de linhas de produtos (pisos, tintas, elétrica, hidráulica, móveis), marcas distribuídas e pedido de orçamento. |
| **Instagram / Facebook** | Média | Divulgação de ofertas, lançamentos de acabamentos/móveis e campanhas locais com *Click-to-WhatsApp*. |
| **Marketplaces** | Baixa/Média | Relevante para ferramentas, ferragens e móveis embaláveis; limitado para materiais pesados/brutos por custo de frete. |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Catálogo digital pesquisável** (produtos organizados por categoria/marca, com medidas ou especificações).
2. **Orçamento online / carrinho de cotação** (permite listar itens ou enviar lista de obra para orçamento).
3. **E-commerce com cálculo de frete regional ou retirada em loja** (para itens de varejo/acabamento/móveis).
4. **WhatsApp comercial estruturado** (link direto no site e, quando aplicável, catálogo no WhatsApp Business).
5. **Informações logísticas claras** (área de entrega, horário de funcionamento, endereço com mapa e HTTPS).

---

## 3. Sinais observáveis no site (padrões técnicos para F3-01)

| Funcionalidade / Canal | Sinal observável no HTML/DOM | Padrão técnico concreto (regex / seletor / domínio) |
|---|---|---|
| **E-commerce / Catálogo** | Plataforma de loja ou catálogo web | `vteximg.com.br` / `vtexassets.com`, `wp-content/plugins/woocommerce`, `cdn.shopify.com`, `tiendanube.com` / `nuvemshop`, `images.tcdn.com.br` (Tray), `cdn.awsli.com.br` (Loja Integrada), `magento` / `Mage.` |
| **Carrinho de orçamento / cotação** | Formulário ou botão de cotação | `<form>` ou `a[href]` contendo `(orcamento|cotacao|solicitar-orcamento|lista-de-materiais)` ou plugin WooCommerce `yith-woocommerce-request-a-quote` |
| **Cálculo de frete / CEP** | Campo de CEP na página de produto | `input` com `name`/`id`/`placeholder` combinando `(cep|zipcode|frete|calcular-frete)` |
| **WhatsApp comercial** | Link direto ou botão flutuante | `href` contendo `wa.me/`, `api.whatsapp.com/send` |
| **Redes sociais** | Links oficiais | `a[href*="instagram.com/"]`, `a[href*="facebook.com/"]` |
| **Identidade estruturada** | Schema.org JSON-LD | `"@type": "HardwareStore"`, `"HomeGoodsStore"`, `"FurnitureStore"`, `"Product"` |
| **Catálogo em PDF** | Links para arquivos PDF de produtos/ofertas | `a[href$=".pdf"]` com texto/URL contendo `(catalogo|encarte|ofertas|tabloide|tabela)` |

---

## 4. Lacunas que viram oportunidades (§10 — hipóteses verificáveis)

- **Hipótese 1 (catálogo ausente ou apenas em PDF):** Loja com site institucional sem catálogo navegável (ou apenas encarte em PDF) → oportunidade potencial de catálogo digital pesquisável com botão de orçamento por item.
- **Hipótese 2 (orçamento sem fluxo estruturado):** Loja que recebe listas de obra apenas por mensagem solta sem formulário/carrinho de cotação localizado → oportunidade potencial de formulário estruturado de orçamento e cálculo de frete/área de entrega.
- **Hipótese 3 (site ausente ou não responsivo):** Estabelecimento físico sem site próprio localizado ou sem HTTPS/mobile → oportunidade potencial de presença web leve integrada ao WhatsApp e Google Business.

*(Todas as lacunas são hipóteses a validar no piloto; não inferir faturamento ou intenção de compra.)*

---

## 5. Fontes públicas (acesso em 2026-12-03)

- **Classificação de CNAEs do segmento (`config/segmentos.toml`, v3 — lido):** URLs oficiais IBGE/CONCLA para `4744001`, `4744005` e `4744099` (ex.: https://servicodados.ibge.gov.br/api/v2/cnae/subclasses/4744099 — *"COMÉRCIO VAREJISTA DE MATERIAIS DE CONSTRUÇÃO EM GERAL"*).
- **WhatsApp Click-to-Chat (`wa.me` — lido, HTTP 200 em 2026-12-03):** https://faq.whatsapp.com/5913398998672934 — título: *"Como usar o recurso de conversa em um clique | Central de Ajuda do WhatsApp"*.
- **Schema.org `HardwareStore` (lido, HTTP 200 em 2026-12-03):** https://schema.org/HardwareStore — tipo oficial Schema.org para lojas de ferragens e materiais de construção (sinal JSON-LD na §3).
- **Estudo ou página específica pública que quantifique a importância dos canais digitais em materiais de construção e móveis:** `não localizado` *(a priorização da §1 é registrada como hipótese, sem fonte pública específica aberta)*.
- **Domínios de scripts/CDNs de plataformas de e-commerce e plugins de cotação (§3):** `não testado` em sites reais nesta etapa.

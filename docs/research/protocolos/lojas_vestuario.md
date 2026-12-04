# Protocolo de Segmento — Lojas de Vestuário e Calçados (`lojas_vestuario`)

- **Slug em `config/segmentos.toml`:** `lojas_vestuario` (`relevancia = "media"`, `operacao = "presencial"`)
- **CNAEs cobertos:** `4781400`, `4782201` (`config/segmentos.toml`, v3)
- **Data de acesso às fontes:** 2026-12-03 (**lido** apenas nas URLs específicas da §5; padrões de plataformas da §3 **não testados** contra sites reais de empresas, conforme regra 14 do `AGENTS.md` — a F3-01 só afirma o que efetivamente casar no HTML).

---

## 1. Canais digitais que importam *(hipótese, sem fonte pública específica aberta)*

| Canal | Importância | Papel no segmento |
|---|---|---|
| **Instagram** | Alta | Vitrine visual principal, lançamentos de coleção, prova social e direcionamento para loja/WhatsApp. |
| **Site próprio / Loja virtual (e-commerce)** | Alta | Catálogo pesquisável com tamanhos/cores, carrinho, checkout, frete e política de trocas. |
| **WhatsApp comercial** | Alta | Atendimento consultivo (dúvidas de caimento/medidas), venda assistida e reserva de peça. |
| **Google Business** | Média/Alta | Localização da loja física, horário e fotos da vitrine. |
| **Marketplaces** | Média | Canal complementar de escala (Mercado Livre, Shopee, Magalu, Dafiti, etc.), quando aplicável. |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Loja virtual funcional (e-commerce)** com grade de tamanho/cor, carrinho e checkout online.
2. **Catálogo digital navegável** (mesmo sem checkout, permitindo ver peças e preços antes de chamar no WhatsApp).
3. **Provador virtual / tabela de medidas** (reduz trocas e devoluções).
4. **Integração omnichannel** (retirada em loja física / consulta de estoque).
5. **Política de trocas e devoluções publicada** + HTTPS válido e layout responsivo mobile.

---

## 3. Sinais observáveis no site (padrões técnicos para F3-01)

| Funcionalidade / Canal | Sinal observável no HTML/DOM | Padrão técnico concreto (regex / seletor / domínio) |
|---|---|---|
| **Plataforma de e-commerce** | Scripts, CDNs ou `meta[name="generator"]` | `cdn.shopify.com` / `Shopify.theme`; `d26lpennugtm8s.cloudfront.net` ou `tiendanube.com` / `nuvemshop.com.br`; `vteximg.com.br` / `vtexassets.com`; `images.tcdn.com.br` (Tray); `wp-content/plugins/woocommerce` (WooCommerce); `cdn.awsli.com.br` (Loja Integrada); `wake.tech` / `fbitsstatic.net` |
| **Carrinho / Checkout** | Rotas e links transacionais | `a[href]` contendo `/cart`, `/carrinho`, `/checkout`, `/sacola`, `/minha-conta` |
| **Provador virtual** | Scripts de provador virtual BR | `script[src]` contendo `sizebay.com`, `provadorvirtual`, `audaces`, `virtusize.com`, `fitanalytics` |
| **WhatsApp comercial** | Botão/link direto | `href` contendo `wa.me/`, `api.whatsapp.com/send` |
| **Instagram / Redes** | Links oficiais | `a[href*="instagram.com/"]`, `a[href*="tiktok.com/"]`, `a[href*="pinterest.com/"]` |
| **Estrutura de produto** | Schema.org JSON-LD | `"@type": "ClothingStore"`, `"ShoeStore"`, `"Product"`, `"Offer"` |
| **Política de trocas** | Links institucionais no rodapé | `a[href]` contendo `troca`, `devolucao`, `devolucoes`, `frete`, `entrega` |

---

## 4. Lacunas que viram oportunidades (§10 — hipóteses verificáveis)

- **Hipótese 1 (vitrine sem e-commerce):** Loja com presença em redes sociais/site institucional, mas sem loja virtual ou catálogo estruturado localizado → oportunidade potencial de catálogo digital ou e-commerce leve integrado ao WhatsApp/Instagram.
- **Hipótese 2 (ausência de guia de medidas / trocas):** E-commerce ativo sem tabela de medidas, provador virtual ou política de trocas localizada → oportunidade potencial de melhoria de conversão e redução de devoluções.
- **Hipótese 3 (inconsistência entre canais):** Site próprio desatualizado, sem HTTPS ou sem link recíproco para Instagram/WhatsApp → oportunidade potencial de unificação de presença digital e consistência de marca (§10 do brief).

*(Todas as lacunas são hipóteses a validar no piloto; não inferir faturamento ou intenção de compra.)*

---

## 5. Fontes públicas (acesso em 2026-12-03)

- **Classificação de CNAEs do segmento (`config/segmentos.toml`, v3 — lido):** URLs oficiais IBGE/CONCLA para `4781400` e `4782201` (ex.: https://servicodados.ibge.gov.br/api/v2/cnae/subclasses/4781400 — *"COMÉRCIO VAREJISTA DE ARTIGOS DO VESTUÁRIO E ACESSÓRIOS"*).
- **Brief do projeto (`docs/brief/01-prompt-original.md`, §10 — lido em 2026-12-03):** *"Loja com identidade visual inconsistente entre canais."*
- **WhatsApp Click-to-Chat (`wa.me` — lido, HTTP 200 em 2026-12-03):** https://faq.whatsapp.com/5913398998672934 — título: *"Como usar o recurso de conversa em um clique | Central de Ajuda do WhatsApp"*.
- **Schema.org `ClothingStore` (lido, HTTP 200 em 2026-12-03):** https://schema.org/ClothingStore — trecho literal da meta description: *"Schema.org Type: ClothingStore - A clothing store."*
- **Estudo ou página específica pública que quantifique a importância dos canais digitais em lojas de vestuário:** `não localizado` *(a priorização da §1 é registrada como hipótese, sem fonte pública específica aberta)*.
- **Domínios de scripts/CDNs de plataformas de e-commerce e provador virtual (§3):** `não testado` em sites reais nesta etapa.

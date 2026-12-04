# F3-01 — Revisão (Gerente Claude, 2026-12-03)

**Rodada 1: devolvida.** Formato da saída certo. Mas as assinaturas "fortes" casam em qualquer lugar do HTML bruto e geram `confirmado` falso. Sondagens que fiz:

| HTML | Resultado errado |
|---|---|
| `<p>Veja como o cdn.shopify.com funciona; fale em nuvemshop.com</p>` | shopify e nuvemshop `confirmado` |
| `<div class="gtm-wrapper">` | gtm `confirmado` |
| `<a href="https://kawa.me/x">` | whatsapp `confirmado` |
| `<script>window.__RUNTIME__={}</script>` | vtex `confirmado` |
| `<p>We portray the best trays</p>` | tray `provável` |
| `<p>Em breve novidades no cardapio</p>` | site em construção `provável` |

Corrigir:
1. Padrão forte só vale em contexto estrutural: `src`/`href` de `script`, `link`, `iframe`, `img`; `meta generator`; corpo de `script` (para `gtag(`/`fbq(`); cabeçalho. Nunca em texto visível nem em comentário.
2. Plataforma (CMS): `<a href>` não conta. Delivery, agendamento e WhatsApp: `<a href>` conta.
3. Domínio comparado pelo host da URL (igual ou subdomínio), não por trecho da string.
4. `GTM-XXXX` sensível a maiúsculas e dentro de script/iframe. Tirar `__RUNTIME__` sozinho.
5. Menção fraca com limite de palavra; "em breve" sozinho não é site em construção (exigir página quase sem outro conteúdo, ou só "em construção"/estacionado).
6. Transformar as seis sondagens em testes negativos.

**Rodada 2: aceita.** As sondagens não dão mais falso positivo. Corrigi eu: o trecho de evidência guardava o telefone do link `wa.me` (agora mascarado, com teste). 52 testes passam. Assinaturas de plataformas não testadas em sites reais.

# F3-01 — Detecção determinística de tecnologias (executor: Pesquisador Codex, conta Codex 1, depois da F1-12; dono: Gerente Claude)
Fase 3 do brief. Entrada: o HTML e os cabeçalhos já coletados pelo verificador (F2-02); **nenhuma requisição nova**.
- `ics/tecnologias.py` + `config/tecnologias.toml` com assinaturas: CMS (WordPress, Wix, Squarespace, Shopify, Nuvemshop, Tray, Loja Integrada, VTEX), cardápio e delivery (iFood, Anota AI, Goomer), agendamento (Booksy, Trinks, Agendor, Simples Agenda), WhatsApp (wa.me e api.whatsapp), chat, pixels e analytics (GA4, GTM, Meta Pixel), certificado HTTPS, viewport móvel, e marcadores como "site em construção" ou domínio estacionado.
- Cada detecção traz a **evidência**: o padrão que casou e o trecho, ou o cabeçalho. Estado `confirmado` para assinatura forte (script ou meta generator da plataforma) e `provável` para fraca (só nome no texto).
- Saída: uma observação `site_tecnologias` por candidato, com a URL candidata no valor (mesma lição do item 7 da F2-02).
- Testes só com fixtures de HTML inventado, incluindo falsos positivos: a palavra "shopify" num texto de blog não é loja Shopify.
Sem rede e sem commit.

# F0-10 — Revisão da pesquisa para o piloto (1ª rodada)
Gerente Claude, 2026-12-03. Executores: Bucha Antigravity (A), Antigravity 5 (B, C). Tempo declarado: A ~4m35s, B+C ~6 min; tokens indisponíveis.

## Conferido por mim (testado)
`robots.txt`: Solutudo 403, GuiaMais 403, Anota AI 403, Google 200 com `Disallow: /search`; RDAP `registro.br` 200. Não repeti os testes do Common Crawl.

## Veredito: devolvida para correção
**A (`docs/research/fontes-presenca.md`)**
1. O RDAP devolve aviso de uso não registrado: política de uso e privacidade do NIC.br; "Distribution, commercialization, reproduction, and use for advertising or similar purposes are expressly prohibited". Citar o trecho e o link da política e rever o veredito para um piloto comercial.
2. Termos não acessados em Booksy, Doctoralia, Rappi, Aiqfome, Bing e Microsoft: a tarefa pede o que os termos dizem.
3. Sem fonte: "resumo secundário" sobre a Trinks; "Aiqfome forte no interior de SP"; plano da Brave citado só pela página inicial.

**B (`docs/research/protocolo-evidencia.md`)**
4. "Padrões conhecidos" dos três segmentos afirmam fatos sem fonte ("muitos restaurantes…", "alta concentração em Instagram…", "clínicas… WordPress antigo"). Viram hipóteses a medir no piloto.
5. Prazos (18 meses; 90/120/180 dias) são propostas e precisam estar marcados assim.
6. Clínica: não coletar nomes nem registros de profissionais (dado pessoal, ADR-008).

**C (`docs/research/common-crawl.md`)**
7. "Legalmente limpo" não se sustenta; tirar. Conferir a afirmação de bucket S3 público sem autenticação.

## Lacuna para o Maestro (não é erro dos executores)
Sem buscadores e sem diretórios, o piloto não tem como **descobrir** site de um estabelecimento: o CDX só confere um domínio que já se conhece. Caminhos possíveis, a decidir: tag `website` do OSM/Geofabrik; busca manual do operador na amostra de 300; domínio do e-mail cadastral da Receita (o importador não guarda e-mail hoje; exigiria decisão de minimização).

## 2ª rodada (2026-12-03)
**Aceitas A, B e C.** Itens 1–7 corrigidos (A conferida pelo relato e pelas linhas alteradas; B e C conferidas nos arquivos). Termos de Booksy, Doctoralia, Rappi e Aiqfome continuam `não verificado` (404 ou página sem texto).

**Decisões do Maestro sobre a descoberta de sites:** (a) tag `website`/`url`/`contact:website` do OSM por extrato Geofabrik (ODbL), casamento determinístico por nome normalizado e distância ao ponto da F1-08 — **ainda sem tarefa aberta**; (b) domínio do e-mail cadastral (ADR-008 emenda 1) — `tasks/F1-07e-detalhe.md`; (c) busca manual só para o padrão-ouro da validação. RDAP do registro.br: não usar.
Ressalva para o piloto: domínio repetido em muitos CNPJs costuma indicar terceiro (hipótese a medir, ex.: escritório de contabilidade); tratar como pista fraca.

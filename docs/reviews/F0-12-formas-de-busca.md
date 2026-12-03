# F0-12 — Consolidado: busca web para o piloto

2026-12-03, Gerente Claude. Entregáveis revisados: `docs/research/apis-busca.md` (Bucha Antigravity 5) e `docs/research/formas-de-busca.md` (Pesquisador Codex). Tudo documental: nenhuma conta, chave ou consulta. **Não reabri as páginas**; confiro coerência e trechos citados.

## Resultado
**Nenhuma opção pesquisada permite hoje busca web automatizada em lote com custo zero, sem cartão, com autorização para guardar o resultado.**

| Opção | Veredito | Motivo (detalhe e trecho nos entregáveis) |
|---|---|---|
| Google Custom Search JSON | não usar | fechada a clientes novos; encerra 2027-01-01 |
| Bing Search API | não usar | desligada em 2025-08-11 (confirmação secundária) |
| Brave, Mojeek | não usar | exigem cartão no cadastro |
| Yandex | não verificado | CAPTCHA, não contornado |
| Exa | não usar | termos 4.2(a) proíbem copiar/armazenar resultados; plano grátis "For Individuals" |
| Tavily | não verificado | sem cartão e 1.000 créditos/mês, mas não autoriza armazenar; 6.5 permite reter e treinar com consultas e saídas |
| Gemini grounding, OpenAI web search | não usar | restrição de armazenamento / custo |
| Perplexity, Serper, SerpAPI, browser-use, Atlas, Neon | não verificado | termos não lidos por inteiro |
| Navegadores agênticos e interfaces das assinaturas | não usar em lote | termos vedam acesso automatizado; ADR-007 |
| Google Places | não usar para catálogo | exige conta de faturamento; só `place_id` (e lat/lon por 30 dias) pode ser guardado |
| Instagram/Facebook API | não é descoberta | exige conta profissional e permissões |
| Wikidata | usar como auxiliar | CC0; cobertura de pequeno negócio local não verificada, provavelmente baixa |

## Recomendação para o piloto de 300 (ADR-011)
1. **Descoberta sem buscador:** tags de site do OSM (F1-11), depois domínio de e-mail (ADR-008 emenda 1), Wikidata como auxiliar.
2. **Associação e verificação:** só sobre candidatos, lendo o site do próprio estabelecimento (robots respeitado, guarda SSRF). Instagram/Google: registrar o link que o próprio site publica, sem raspar.
3. **Padrão-ouro:** busca manual humana, cega, como já decidido. Não vira fonte automática.
4. **Medir antes de comprar solução:** a fração sem candidato e o recall contra o padrão-ouro dizem se falta busca. Quem ficar sem candidato é `não localizado`.

Nada exige ação do operador agora. Se o recall for insuficiente, a decisão é dele: orçamento, ou esclarecimento por escrito com um fornecedor.

## Ressalvas
- `formas-de-busca.md` ainda diz "Exa não verificado" e não cita o OSM: nesses pontos vale este consolidado. A recomendação dele de "consultas pontuais" na verificação não amplia o uso manual além do padrão-ouro.
- Devolvidos uma vez cada: veredito "usar" da Tavily sem termos lidos; referência inexistente à `apis-busca.md` sobre Places.
- Termos mudam: reconferir antes de qualquer integração.

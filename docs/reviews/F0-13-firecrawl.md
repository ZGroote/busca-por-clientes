# F0-13 — Consolidação (Gerente Claude, 2026-12-04)

Conferi por leitura (sem chamar a API) os termos, o README e a página de limites.

**Veredito: não usar o Keyless nem o Cloud no piloto.** A F0-12 fica de pé: não há ainda busca grátis utilizável.
1. Termos, §5.d.1 (revisão de 2026-10-07): "Use the Services for any commercial purposes except as expressly authorized by Firecrawl". É proibição geral, não só de revenda, e este projeto é comercial. Os termos não dizem que plano pago vale como autorização.
2. Origem: a busca na web aberta passa por um provedor upstream não identificado. Não dá para excluir raspagem de buscador.
3. Guardar resultados: os termos não tratam disso. Não verificado.

**Correção a uma premissa da tarefa:** as fontes oficiais se contradizem sobre os 1.000 créditos. O README diz "1,000 free credits a month with no API key or signup"; a página de limites dá os 1.000 à chave Free (com cadastro) e diz que o Keyless tem teto diário por IP sem número publicado. Também não ficou claro no README se o Keyless inclui busca; a página de limites diz que sim.

**O que mudaria o veredito:** autorização expressa por escrito da Firecrawl para uso comercial, com a identidade do provedor de busca e o direito de guardar. Pedir isso é contato com empresa: decisão do operador.

**Firecrawl Local** (renderiza JavaScript sem nuvem, com `FIRECRAWL_CLOUD=off`): reavaliar depois do piloto só se a fração de `JavaScriptRequired` justificar. Antes de usar: robots.txt parece falhar aberto, não há teto conservador por host e não há como passar pelo nosso transporte anti-SSRF (lido, não testado).

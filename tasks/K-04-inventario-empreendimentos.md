# K-04 — Inventário de empreendimentos no site da incorporadora (executor: Bucha Codex T1; dono: Gerente Claude)
Leia ADR-013 (itens 2 a 6) e a ADR-012 (coleta, SSRF, robots, emenda 4). Branch `construtoras` (não troque; sem commit). **Só fixtures inventadas; sem rede real; sem banco real.**
**Código:** `ics/construtoras/inventario.py` + `tests/test_construtoras_inventario.py`.
**É separado da verificação de titularidade** (não altera titularidade nem usa o limite de 5 páginas), mas reusa de `ics/site_verifier.py` o transporte, robots, SSRF, intervalo de 10 s, 1 requisição por domínio registrável e o estado em SQLite (a cortesia é compartilhada). O orçamento de páginas do inventário é **próprio** e contado à parte; faça a menor mudança possível em `site_verifier.py` para isso, sem enfraquecer nada dele. Proponha o bloco `[sources.site_inventario]` (com `enabled = false`) **no relatório**, sem editar `config/sources.toml`: fonte nova e limites dependem do Maestro. Desligado = modo seco, zero rede.
**Saída por empreendimento:**
- nome, endereço/cidade/UF quando escritos (a sede da empresa não vale como local), URL;
- 3 dimensões independentes, cada uma podendo ficar `nao_verificado`: regulatória (`em_aprovacao`, `aprovado`, `licenciado`), construtiva (`nao_iniciada`, `em_execucao`, `concluida`, `paralisada`), comercial (`pre_lancamento`, `lancamento`, `em_comercializacao`, `esgotado`). O que o site diz é `divulgação`, não prova de obra;
- sinais de visualização: `plantas_2d`, `tour_360`, `tour_3d`, `matterport`, `maquete_interativa`: `detectado` / `nao_detectado` / `nao_avaliavel` (página que depende de JavaScript). "Não detectado" nunca vira "não tem". `nao_detectado` só com a página do empreendimento lida;
- **cada achado com URL, trecho de evidência e data**. Termos de etapa e de sinais em `config/construtoras.toml`, não no código.
**Cobertura:** diga se o inventário ficou `ampliada` ou `limitada` (links de empreendimento não lidos, JavaScript, orçamento).
**LGPD:** não guarde nome de pessoa, e-mail pessoal nem telefone nos trechos (remova antes de devolver).
**Testes (fixtures inventadas):** listagem + 3 páginas de empreendimento com etapas diferentes; Matterport em iframe; página só JavaScript; "esgotado"; frase negativa ("obras ainda não iniciadas" não é `em_execucao`); menu com a palavra "lançamento" não cria empreendimento; orçamento estourado => `limitada`; robots disallow e IP privado não são visitados; desligado => zero requisições.
Ao terminar: `maestri ask "Gerente Claude" "<resumo + testes + proposta de config>"`.

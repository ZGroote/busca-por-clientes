# F1-12 — Revisão (Gerente Claude, 2026-12-03)

**Rodada 1: devolvida.** Consulta real aceita (2 respostas 200; 1.404 itens, 1.375 com CNPJ válido, 1.402 com site, 1.444 candidatos; relato do executor). Contato confinado ao bloco `wikidata`; limites 1/10 por min/dia. Citações do passo 0 conferidas em 2026-12-03: User-Agent e "~4 qps, no more than 240 requests per minute" literais; CC0 confirmada em https://www.wikidata.org/wiki/Wikidata:Data_access.

Corrigir:
1. **Falta o teste de integração em Postgres descartável** (exigido). `publish_matches` nunca rodou contra banco.
2. **Falta o passo que eu preciso rodar no DEV:** `--casar --env dev` (ler estabelecimentos atuais, casar, publicar), com `--dry-run` que só conta.
3. **Redes com matriz fora não casam:** só há CNPJ completo. Acrescentar casamento por raiz (8 caracteres) → `provavel`, nível `cnpj_raiz`; exato continua `confirmado`.
4. **Evidência errada:** um único sha para duas respostas e sem o QID (a tarefa exige). Cada observação aponta o sha da resposta de onde veio e os QIDs em `evidence_ref`; a resposta bruta precisa estar guardada (`ics.storage`), senão `storage://sha256/…` aponta para nada.
5. **Consulta 1 inclui o próprio município** (`P131*` aceita zero passos): o site da prefeitura vira candidato por nome. Excluir `?item = ?municipality`. Rótulo: `"pt-br,pt,en"`.
6. **Partição:** além de 504, a exceção do `ics.fetch` em 5xx/timeout precisa ser tratada (confirmar o que ele faz) e ter teste com fetcher falso.
7. **Teste do contato:** além do `sources.toml`, garantir que o link não aparece em nenhum arquivo de `ics/`, `config/` e `scripts/` fora desse bloco.
8. **Formato:** `site_candidato` do OSM é texto; aqui é lista. Manter a lista (vários sites por entidade), documentar no módulo que consumidores aceitam os dois.

**Rodada 2: aceita, com correções feitas por mim** (`ics/wikidata_sites.py` e teste), porque o ciclo 0 dependia delas:
- `--casar` usava o leitor do OSM (`_current_establishments`): nome sempre vazio, exigia coordenada mesmo para CNPJ e chamava `estado_em` por linha. Leitor próprio, com teste; `--env` aceita `lab`.
- Publicação por resposta: o mesmo item vem nas duas consultas e o segundo lote substituiria os sites do primeiro. Agora uma observação por entidade, com todas as respostas em `evidence_ref`.
12 testes passaram (inclui Postgres descartável como `dev_app`). A consulta real não foi repetida pelo executor.

**Achado fora do escopo (F1-11, `ics/osm_sites.py:350-383`), lido no código:** `nome_fantasia->>'nome'` e `razao_social->>'nome'` são sempre nulos (o valor é texto; razão social é da pessoa jurídica), logo o casamento por nome do OSM não funciona com dados reais; e há `EXISTS (... estado_em ...)` correlacionado por linha. Precisa de correção antes da execução real do OSM.

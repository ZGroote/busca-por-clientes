# F1-10 — Mapear território: setor censitário, bairro, região (dono: Gerente Claude; executores: Bucha Antigravity 4 = pesquisa + código geo, T2 = testes)
Brief §5 (hierarquia País → … → Bairro → Região comercial → Estabelecimento). Depende do ponto da F1-08 (Gerente Codex); comece com fixtures.
Mesma regra de proteção de dados da F1-09: buchas Antigravity não consultam bancos nem pastas de dados.
## Entregáveis
1. **Pesquisa curta** (`docs/research/malhas-ibge.md`): qual arquivo oficial do IBGE 2022 traz setores censitários e bairros de São Carlos (3548906), com URL, tamanho, formato, colunas (CD_SETOR, CD_BAIRRO, NM_BAIRRO…), licença e host. Conferir se São Carlos tem bairros oficiais na malha; se não tiver, dizer.
2. **Fonte** `ibge_geo` em `config/sources.toml` (desabilitada até a revisão), com `allowed_hosts` do IBGE. Download por `fetch_stream`, recorte só de São Carlos → `StorageManager`. Nada do estado inteiro guardado no HOT.
3. **Migração** 0104 (faixa 0100–0199), aditiva, `lock_timeout` curto: tabelas de setor e bairro com geometria PostGIS (mesmo SRID da F1-08; combine com o Gerente Codex por meio do Maestro, se precisar).
4. **Atribuição** (`ics/geo/territorio.py`): ponto do estabelecimento → setor → bairro (point-in-polygon). Sem ponto, usar o campo BAIRRO do CNPJ normalizado e casado por nome (nível `nome_bairro`); sem casamento, `não localizado`. Gravar como observação com nível e versão.
5. **Saídas para o operador:** agregado bairro × segmento (da F1-09) em CSV; GeoJSON só com polígonos de bairro e contagens (sem pontos de empresas); página `docs/mapa/index.html` estática e offline, que desenha os polígonos coloridos pela contagem, **sem tiles externos**.
6. **Região comercial:** proposta de regra determinística (ex.: aglomerados de densidade de estabelecimentos relevantes por setor), só documentada. Implementação depois do piloto.
Testes com polígonos sintéticos (ponto dentro, fora, na borda, sem ponto, bairro por nome). `--basetemp` próprio; sem commit.

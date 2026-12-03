# F1-08 — Geolocalização por CNEFE 2022 (dono: Gerente Codex; executores Bucha Codex / Bucha Antigravity 2)
Leia ADR-004, 005, 006, 008, 009 (R1–R12) e docs/reviews/F0-07-fontes.md (CNEFE conferido: `3548906_SAO_CARLOS.zip`, 3.169.010 bytes, 143.200 linhas; 7.305 sem número). Use `ics.fetch`, `ics.storage`, `ics.temporal`; não reimplemente nada deles. Nada de serviço externo de geocodificação (Nominatim/Overpass/Google: proibidos, ADR/fontes).
## O que fazer
1. **Fonte:** habilite **só** `ibge_cnefe` em `config/sources.toml`. Baixe `3548906_SAO_CARLOS.zip` (São Carlos, IBGE 3548906) por `fetch_stream` → `StorageManager.put(group="ibge/cnefe/2022/3548906", reproducible=True)`, com sha256 e tamanho no manifesto. Registre a atribuição ao IBGE.
2. **Carga:** migração na faixa 0200–0299 (próxima livre: 0202), aditiva e com `lock_timeout` curto. Tabela de referência `cnefe_endereco`, ou nome equivalente, com geometria PostGIS (SRID 4674 ou 4326, justifique), CEP, logradouro normalizado, número, `NV_GEO_COORD` e espécie. Recarga idempotente. Lembre que o backfill B4 está escrevendo no `ics_dev`: nada de lock longo, nada de zerar.
3. **Casamento** estabelecimento (endereço composto, ADR-009 R5) ↔ CNEFE, **determinístico**, em níveis:
   `numero_exato` (CEP + logradouro normalizado + número) → `logradouro_cep` (mesmo CEP e logradouro, número mais próximo, distância em números registrada) → `cep` (centroide dos pontos do CEP) → `não localizado`.
   Normalização com `unaccent` e tipo de logradouro (R./RUA, AV./AVENIDA, etc.) em função testada. Nunca invente coordenada: sem casamento = `não localizado`.
4. **Resultado como observação** (ADR-009): atributo `localizacao` da fonte `geocode_cnefe`, com ponto, nível de casamento, `NV_GEO_COORD` e referência ao objeto do CNEFE. Só para estabelecimentos **ativos** no estado mais recente. Recalcular = idempotente (R12).
5. **Medir e reportar:** taxa por nível (total e por bairro, se houver), estabelecimentos fora do polígono do município (sanidade), tempo, RAM e espaço. **Amostra de validação:** 30 casos `numero_exato` e 30 `logradouro_cep` sorteados com semente fixa. Liste CNPJ mascarado, endereço e coordenada para conferência visual, sem serviço externo. O Gerente Claude ou o Maestro conferem.
## Testes (antes do código)
Normalização (acentos, abreviações, "S/N", números com letra), cada nível de casamento, não inventar coordenada, idempotência, empate (dois pontos no mesmo número → centroide e registro), CNEFE sem número. Fixtures sintéticos: sem rede nos testes. `--basetemp` próprio.
## Execução
`uv run python -m ics.geo.cnefe --env dev` (carga + casamento). Só DEV. Consolidado ao Maestro, com números, amostra e caminhos. Sem commit: o Maestro revisa e commita.

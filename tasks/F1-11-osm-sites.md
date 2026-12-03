# F1-11 — Sites e pontos do OpenStreetMap via extrato Geofabrik (dono: Gerente Codex; executores Bucha Codex / Bucha Antigravity 2)
Decisão do Maestro (descoberta de sites, opção a). Leia ADR-005/006/008/009 e docs/research/fontes.md (Geofabrik).
**Regra 14 do AGENTS.md:** o Antigravity 2 não acessa bancos nem pastas de dados. Fica com pesquisa e fixtures.
## 0. Antes de baixar (bloqueante)
Verificar e registrar (link + trecho + data) os termos do **servidor** Geofabrik (F0-07, item 4 em aberto) e a licença ODbL dos dados: atribuição "© OpenStreetMap contributors" e o que a ODbL exige de um banco derivado (share-alike vale para banco **público** derivado; nosso uso é interno). Se os termos proibirem download automatizado, pare e reporte.
## 1. Fonte e recorte
Fonte `osm_geofabrik` em `config/sources.toml` (`allowed_hosts` do Geofabrik), limites conservadores: 1 download por dia. Baixar `sudeste-latest.osm.pbf` (~825 MiB) **em streaming para um arquivo temporário**, que é apagado ao final; o C: tem ~21 GB. Recorte só de São Carlos: bbox do município com folga, ou o polígono da F1-10 quando existir. Ferramenta: `osmium` portátil em `C:\ics\bin`, se houver binário oficial para Windows, ou biblioteca Python já madura (`pyosmium`). Justifique a escolha. Guarde só o recorte, via StorageManager (`reproducible=True`); o arquivo do Sudeste não fica no HOT.
## 2. Dados
Migração 0203, aditiva: tabela `osm_poi` (osm_type, osm_id, versão, ponto, name, brand, amenity/shop/craft/office/healthcare, website, contact:website, url, opening_hours, `addr:*`), com a data do extrato. **Telefone e e-mail do OSM: não importar** (ADR-008).
## 3. Casamento POI ↔ estabelecimento (determinístico)
Candidatos a até X m do ponto `geo` da F1-08 (X por nível de casamento: exato 80 m, logradouro 200 m, CEP 500 m; justifique). Pontuação documentada: nome fantasia ou razão social normalizados (trigram), categoria OSM × segmento (quando a F1-09 existir; antes, só nome) e `addr:housenumber`. Abaixo do limiar = não casado. Empate = não casado e registrado.
## 4. Resultado
Observações (fonte `osm_geofabrik`): `site_candidato` (URL normalizada) e `osm_ref`, sempre **`provável`**, porque só o piloto confirma. Mais: contagem de POIs com site, taxa de casamento por nível e amostra de 30 com CNPJ mascarado.
Testes com PBF/fixtures sintéticos minúsculos; integração com cluster temporário rodando como `_app`. `--basetemp` próprio. Só DEV, sem lock longo (o B4 está rodando). Consolidado ao Maestro; sem commit.

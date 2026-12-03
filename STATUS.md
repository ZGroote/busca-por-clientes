# STATUS

**Fase atual:** 0 — pesquisa e arquitetura. Coleta massiva: **proibida** até validar protocolos no piloto.

## Tarefas
| ID | Tarefa | Dono | Estado | Entregável |
|---|---|---|---|---|
| F0-01 | Postgres+PostGIS portátil, 2 clusters, 3 bancos, backup+restore | Gerente Codex | **feito** (verificado pelo Maestro: PostGIS 3.6.2, isolamento, 127.0.0.1, tarefas agendadas) | `scripts/infra/`, `docs/ENVIRONMENTS.md` |
| F0-01b | Ajustes de infra pós-revisão (roles owner/app, globals, migrações, rclone, RECOVERY) | Gerente Codex | **feito** — backup cifrado no Drive (OAuth próprio), restore remoto ok | idem + `db/migrations/` |
| F0-02 | Viabilidade CNPJ Receita → São Carlos | Bucha Antigravity | em correção (F0-07b) | `docs/research/cnpj-receita.md` |
| F0-03 | Registro de fontes + termos de uso | Bucha Antigravity | em correção (F0-07b) | `docs/research/fontes.md` |
| F0-04 | Inspecionar ZGroote/kit-telemetria | Bucha Codex | **feito** (aceito: reaproveitar desenho de eventos+agregações SQL) | `docs/research/kit-telemetria.md` |
| F0-05 | Revisão crítica da fundação | Gerente Claude | **feito** → ADRs 001–005 emendadas | `docs/reviews/F0-05-fundacao.md` |
| F0-06 | Limites/termos dos provedores + capacidades do Maestri | Gerente Claude | **feito** → ADR-007 | `docs/research/provedores.md` |
| F0-07 | Revisão de F0-02/03 | Gerente Claude | **aceito com ressalvas** (CNEFE p/ geo; Nominatim/Overpass públicos não; CNPJ alfanumérico = texto) | `docs/reviews/F0-07-fontes.md` |
| F1-01 | `ics/fetch.py` (ADR-005) | Bucha Codex → rev. Gerente Claude | **feito** (ressalvas viram F1-05) | `ics/fetch.py`, `tests/test_fetch.py` |
| F1-02 | `ics/storage.py` HOT/COLD (ADR-006) | Bucha Antigravity 2 → rev. Gerente Claude | **feito** — COLD não ligado até teste rclone real |
| F1-05 | Integração fetch+storage, streaming, allowed_hosts, reativação | Gerente Claude + T1/T2 | **feito** (rclone crypt validado em pasta local; Drive real pendente OAuth) | `ics/fetch.py`, `ics/storage.py` |
| F1-06a | Núcleo temporal bitemporal (ADR-009 rev.3) | Gerente Claude + T1/T2 | **feito** (23 testes, 42 mutações) |
| F1-06b | Fila, telemetria, catálogo PG, trigram | Gerente Codex | **feito** (0200/0201, só DEV) | `db/migrations/` |
| F1-07 | Importador CNPJ São Carlos (ADR-010) | Gerente Claude + T1/T2 | **feito** — DEV 2026-11: 121.313 estab. (48.251 ativos) |
| F1-07b/c | Saneamento, R12 precedência por publicação, replay sem rede, arquivamento nacional | Gerente Claude + T1/T2 | **feito** |
| F1-08 | Geolocalização por CNEFE 2022 (níveis de casamento, sem serviço externo) | Gerente Codex + buchas | **feito** (refazer após B4) | `tasks/F1-08-geolocalizacao.md` |
| F0-11 | Bancos em UTF8/ICU pt-BR | Gerente Codex | **feito** OPS/LAB; DEV após B4 | `scripts/infra/recreate-db.ps1` |
| F1-09 | Classificação (segmento, relevância=prioridade, operação) | Gerente Claude + buchas | **feito** | `ics/classify.py` |
| F1-10 | Território por setor censitário + mapa offline | Gerente Claude + buchas | **feito** (bairro declarado a normalizar) | `ics/geo/territorio.py` |
| F0-10 | Pesquisa do piloto (fontes, protocolo de evidência, Common Crawl) | Gerente Claude + buchas | **feito** | `docs/research/` |
| F1-07f | R12 por referência + intervalo Simples/MEI + estado atual materializado | Gerente Claude + T1/T2 | em execução (aplica após B4) | `db/pendentes/` |
| F1-11 | Sites e POIs do OSM (Geofabrik) | Gerente Codex + buchas | em execução | `ics/osm_sites.py` |
| F1-07d | Backfill 43 meses (2023-05→2026-11) em DEV + originais no COLD | Gerente Claude + T1/T2 | em execução (≥8 dias; relatório a cada 10 meses) | `ics/importers/cnpj.py` | `ics/storage.py`, `tests/test_storage.py` |
| F0-08 | Layout oficial do CNPJ | Bucha Antigravity → rev. Gerente Claude | **aceito c/ ressalvas** (parser desbloqueado; PDF sem tipo/tamanho) | `docs/research/cnpj-layout.md` |
| F1-03 | Coletor de tokens por tarefa (logs locais) | Bucha Codex T1 → rev. Gerente Claude | **feito** | `ics/usage.py` |
| F1-04 | Adaptadores de provedor (ADR-007) | Bucha Codex T2 → rev. Gerente Claude | **feito** — antigravity desabilitado no OPS (emenda 1) | `ics/providers/` |

Revisão de F0-02..04 por Gerente Claude quando entregues, em `docs/reviews/`.
Na revisão de F0-03, cobrar: frequência de atualização, confiabilidade, permissão de armazenamento, estado operacional (§6) e fontes de georreferenciamento (CNEFE/IBGE, Nominatim em lote).

## Pendências com o operador
- **Padrão-ouro do piloto:** rotular 100 estabelecimentos às cegas quando o piloto estiver pronto (ADR-011). O Maestro prepara a planilha.
- Backup remoto: Google Drive para Desktop instalado pelo operador (G:). Falta: operador guardar a senha do crypt fora do PC quando F0-01b gerar.
- LGPD: padrão definido na ADR-008 (sem sócios/e-mail/telefone); operador pode revisar.

## Riscos abertos
- Disco C: ~20 GB livres (limiares na ADR-003).
- Isolamento de OPS só por banco/credencial, não por usuário Windows (risco aceito, ADR-002).

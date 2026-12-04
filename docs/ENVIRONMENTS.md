# Ambientes PostgreSQL

PostgreSQL 17 + PostGIS local, sem serviço Windows. OPS roda isolado na porta 5433; LAB e DEV compartilham o cluster da porta 5434, com bancos e roles sem conexão cruzada.

| Ambiente | Banco/role | Porta | Dados | Evidências e backups |
|---|---|---:|---|---|
| OPS | `ics_ops` | 5433 | `C:\ics\data\ops` | `C:\ics\evidence\ops`, `C:\ics\backups\ops` |
| DEV | `ics_dev` | 5434 | `C:\ics\data\labdev` | `C:\ics\evidence\dev`, `C:\ics\backups\dev` |
| LAB | `ics_lab` | 5434 | `C:\ics\data\labdev` | `C:\ics\evidence\lab`, `C:\ics\backups\lab` |

Após `scripts/infra/setup.ps1`, use `scripts/infra/start.ps1` e `scripts/infra/stop.ps1`; ambos aceitam `-Cluster ops` ou `-Cluster labdev` (padrão: ambos). Credenciais ficam fora do repositório em `C:\ics\secrets\.env.ops`, `.env.dev`, `.env.lab` e `.env.admin`. Para outro diretório, defina `ICS_SECRETS_DIR`; os scripts aceitam também `-SecretsDir`. O arquivo `.env.example` contém apenas valores ilustrativos.

Backups e verificações: `scripts/infra/backup.ps1`, `restore-test.ps1` e `stats.ps1`. `schedule.ps1` registra backup diário às 03:00 e restore-test aos domingos às 04:00 para o usuário atual; lançadores ficam em `C:\ics\run-backup.cmd` e `C:\ics\run-restore-test.cmd`.

Para migrar OPS a um Postgres gerenciado, atualize host, porta, banco, usuário e senha em `.env.ops` para o destino e aplique ali, na ordem, os arquivos versionados de `db/migrations/`. A compatibilidade depende de PostGIS e das extensões usadas pelas migrações estarem disponíveis no provedor.

## Verificação executada — 2026-12-03

Binários instalados: PostgreSQL 17.12-2 EDB (Windows x64), SHA-256 `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91`; PostGIS 3.6.2 (bundle OSGeo PG17), MD5 publicado `faca768cc580c4ab2eef621be05b408e`. O bundle PostGIS 3.7.0 também foi validado, mas `CREATE EXTENSION` falhou ao carregar a DLL; a versão 3.6.2 validou e foi mantida.

`SELECT postgis_full_version()` retornou o mesmo resultado em `ics_ops`, `ics_dev` e `ics_lab`:

```text
POSTGIS="3.6.2 3.6.2" [EXTENSION] PGSQL="170" GEOS="3.14.1dev-CAPI-1.20.4" PROJ="8.2.1 NETWORK_ENABLED=OFF URL_ENDPOINT= USER_WRITABLE_DIRECTORY=C:\Users\respawn\AppData\Local/proj" (compiled against PROJ 8.2.1) LIBXML="2.12.5" LIBJSON="0.12" LIBPROTOBUF="1.2.1" WAGYU="0.5.0 (Internal)"
```

Conexões de `ics_dev` a `ics_ops` e `ics_lab`: ambas recusadas. Backups custom e restaurações passaram: `ics_ops: restore OK, extensão/tabelas=1:3`, `ics_dev: restore OK, extensão/tabelas=1:3`, `ics_lab: restore OK, extensão/tabelas=1:3`. `stats.ps1` produziu:

```json
{"databases":[{"bytes":16406195,"database":"ics_ops"},{"bytes":16348851,"database":"ics_dev"},{"bytes":16348851,"database":"ics_lab"}],"directories":{"evidence_ops":0,"backups_lab":3694,"evidence_dev":0,"backups_dev":3694,"evidence_lab":0,"backups_ops":3694},"c_free_bytes":26737172480,"captured_at":"2026-12-03T07:04:39.3977082Z"}
```

Fontes oficiais consultadas em 2026-12-03: [EDB PostgreSQL binaries](https://www.enterprisedb.com/download-postgresql-binaries), [ZIP EDB 17.12-2](https://get.enterprisedb.com/postgresql/postgresql-17.12-2-windows-x64-binaries.zip) e [SHA-256](https://get.enterprisedb.com/postgresql/postgresql-17.12-2-windows-x64-binaries.zip.sha256); [PostGIS PG17 archive](https://download.osgeo.org/postgis/windows/pg17/archive/) e [ZIP 3.6.2](https://download.osgeo.org/postgis/windows/pg17/archive/postgis-bundle-pg17-3.6.2x64.zip) com [MD5](https://download.osgeo.org/postgis/windows/pg17/archive/postgis-bundle-pg17-3.6.2x64.zip.md5).

## Adendo F0-01b

- `.env.ops`, `.env.dev` e `.env.lab` em `C:\ics\secrets` são credenciais `<amb>_owner` usadas pelo executor de migrações. As credenciais de aplicação ficam em `.env.<amb>.app` e usam `<amb>_app`.
- `scripts/infra/backup_state.py` percorre `C:\ics\state` e usa `sqlite3.Connection.backup()` para gerar cópia consistente de cada banco SQLite em `C:\ics\backups\state`, com manifesto e SHA-256. `backup.ps1` executa esse passo antes dos dumps.

### Verificação local F0-01b — 2026-12-03

- Os três bancos têm roles `<amb>_owner` e `<amb>_app`, e `postgis`, `pgcrypto`, `unaccent` e `pg_trgm`. Os fingerprints de `schema_migrations` são iguais; quatro versões estavam no diretório e uma segunda execução marcou todas como já aplicadas.
- O restore-test comparou os nomes e a contagem de linhas de 12 tabelas em cada banco. Login de cada role app passou; `dev_app` não conectou a `ics_lab`.
- O backup local gerou dumps de banco e de globals, checksums, manifesto e espelho incremental de evidências. O restore-test passou após esses dumps. `C:\ics\state` estava vazio, então não houve SQLite real a copiar; o teste temporário com WAL validou a cópia por `sqlite3.Connection.backup()` e o manifesto.
- `stats.ps1` reportou 23.015.694.336 bytes livres e `actions=[]`. Os gatilhos de backup diário, restore-test semanal e startup no logon estão registrados; a verificação de startup passou sem criar alerta.
- Rclone v1.76.0 está em `C:\ics\bin\rclone.exe`; o ZIP foi conferido com SHA-256 `8b4fd2737ade4e70c057ef4a49deb7cffe94b0fb9d7587c189d149823f21a1dc`. Os remotes `drive` (`drive.file`) e `crypt` foram preparados em `C:\ics\secrets\rclone.conf`; OAuth ainda não foi autorizado. Cópia/cryptcheck/retenção passaram apenas com backend local de teste.
- O carregamento de `pgcrypto` falhou com o `libcrypto` 3.0.7 que estava na pasta `bin`; a cópia 3.5.9 do ZIP EDB 17.12-2, SHA-256 `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91`, carregou `pgcrypto.dll` e as quatro extensões foram criadas nos três bancos.

## Verificador de sites (piloto): variáveis de ambiente

O HTML temporário só é guardado se houver destino cifrado (ADR-012, emenda 1). Não existe `C:\ics\secrets\.env.storage`; na rodada do LAB de 2026-12-04 as variáveis foram definidas só no processo que rodou `scripts/piloto/rodar.py`:

| Variável | Valor usado no LAB |
|---|---|
| `ICS_STORAGE_ROOT` | `C:\ics\evidence\lab` (o `rodar.py` já define pelo `--env`) |
| `ICS_COLD_REMOTE` | `crypt:evidence/lab` |
| `RCLONE_BIN` | `C:\ics\bin\rclone.exe` |
| `RCLONE_CONFIG` | `C:\ics\secrets\rclone.conf` |

Sem `ICS_COLD_REMOTE` começando com `crypt:`, o verificador falha **depois** de visitar o site. Defina as variáveis antes de ligar a fonte.

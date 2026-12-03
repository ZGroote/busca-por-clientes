# Revisão independente — F0-01b, item 7

**Escopo:** `db/migrations/0000_teste_vazio.sql` e `scripts/infra/migrate.ps1`.

## Resultado

Revisão estática aprovada para execução controlada nos três bancos locais. A migração 0000 contém apenas comentário. O executor ordena arquivos pelo nome, exige o padrão de versão, recusa diretório vazio, usa UTF-8 sem BOM/LF para lote e SHA-256, adquire advisory lock por banco e compara versões, nomes e hashes aplicados antes de rodar qualquer migração pendente. Cada arquivo e seu registro ficam na mesma transação.

O preflight recusa metacomandos psql, controles de transação, operações incompatíveis com transação, comandos de gestão de roles/bancos, `OWNER TO`, `ALTER SYSTEM`, `COPY ... PROGRAM` e caminhos locais absolutos. As três conexões são validadas antes de iniciar psql e exigem host local, banco, porta e usuário `<amb>_owner`; a senha e `PGCLIENTENCODING` são passados somente ao processo filho.

## Verificações executadas

- Parser PowerShell: OK.
- SHA-256 normalizado para LF: quatro variantes (LF, CRLF, CR e BOM) produziram um único hash.
- Simulação/validador reportados pelo executor: rejeitou 13 exemplos proibidos e aceitou 3 exemplos válidos.
- Em execução local, as quatro migrações disponíveis (`0000`, `0100`, `0101`, `0102`) foram registradas nos três bancos com fingerprints iguais. A segunda execução marcou todas como já aplicadas.
- Login de cada `<amb>_app` validado; privilégios DML em `schema_migrations` e ausência de `CREATE` no schema público conferidos. A conexão `dev_app` → `ics_lab` foi recusada.
- Restore-test local comparou contagens de linhas em 12 tabelas por banco.
- Nenhum valor de segredo foi impresso.

## Limite da revisão

Operações futuras não transacionais, como `CREATE INDEX CONCURRENTLY`, exigem procedimento separado, fora deste executor.

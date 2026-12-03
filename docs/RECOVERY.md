# Recuperação total

Este procedimento usa os dumps locais/remotos e o repositório como fonte dos scripts. O primeiro envio real e o restore-test a partir do Drive foram validados em 2026-12-03; o ensaio remoto segue mensal, conforme ADR-003.

## Antes do incidente

- Guarde cópias offline de `C:\ics\secrets\.env.crypt`, `rclone.conf` e `google-oauth.txt`. Sem a senha do remote `crypt`, os arquivos no Drive não podem ser descriptografados; sem o client ID/secret próprio em `google-oauth.txt`, o remote Drive pode não conseguir renovar o OAuth.
- Preserve também `.env.backup` e os arquivos `.sha256`/`manifest.json` dos backups.
- Credenciais PostgreSQL `.env.admin`, `.env.<amb>` e `.env.<amb>.app` são recriadas por `setup.ps1`; elas não ficam no repositório nem no Drive.

## Em um computador novo

1. Clone o repositório. Baixe os binários portáteis PostgreSQL 17 e PostGIS compatíveis com o pacote desta instalação; confira os hashes publicados antes de extrair para `C:\ics\pgsql`. Os detalhes da versão instalada estão em [ENVIRONMENTS.md](ENVIRONMENTS.md).
2. Execute `scripts/infra/setup.ps1` e `scripts/infra/start.ps1`. Isso inicializa os clusters locais, cria os bancos, roles e extensões, e grava credenciais novas em `C:\ics\secrets`.
3. Copie `rclone.conf`, `.env.crypt`, `.env.backup` e `google-oauth.txt` da cópia offline para `C:\ics\secrets`. Instale rclone pelo pacote oficial e confira a SHA-256. O remote Drive usa o client OAuth próprio `ics-rclone` com `scope=drive.file`; preserve as entradas `client_id` e `client_secret` da seção `[drive]` de `rclone.conf` usando `google-oauth.txt` se precisar reconstruí-la. O remote `crypt` aponta para `drive:ics-cold`.
4. O operador autoriza o remote Drive no navegador com:

   ```powershell
   & 'C:\ics\bin\rclone.exe' --config 'C:\ics\secrets\rclone.conf' config reconnect drive:
   ```

5. Baixe os backups e evidências, sem sincronização destrutiva:

   ```powershell
   & 'C:\ics\bin\rclone.exe' --config 'C:\ics\secrets\rclone.conf' copy crypt:backups 'C:\ics\restore\backups'
   & 'C:\ics\bin\rclone.exe' --config 'C:\ics\secrets\rclone.conf' copy crypt:evidence 'C:\ics\evidence'
   ```

6. Confira todos os sidecars `.sha256` antes de restaurar:

   ```powershell
   Get-ChildItem 'C:\ics\restore\backups' -Recurse -Filter '*.sha256' | ForEach-Object {
       $line = Get-Content -LiteralPath $_.FullName -Raw
       $name = ($line -split '\s+')[1]
       $target = Join-Path $_.DirectoryName $name
       $expected = ($line -split '\s+')[0].ToLowerInvariant()
       $actual = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
       if ($actual -cne $expected) { throw "SHA-256 divergente: $target" }
   }
   ```

7. Restaure os arquivos `globals-*.sql` com `psql` no cluster correspondente e os arquivos `.dump` em seus bancos com `pg_restore --exit-on-error`. O dump de globals pode encontrar roles criadas pelo `setup.ps1`; depois de restaurá-lo, execute `setup.ps1` novamente para alinhar as senhas com os arquivos de `C:\ics\secrets`.
8. Execute `scripts/infra/migrate.ps1`, `scripts/infra/restore-test.ps1` e `scripts/infra/stats.ps1`. Confirme os fingerprints de `schema_migrations`, as extensões e as contagens de linhas antes de retomar a operação.

## Ensaio mensal a partir do Drive

Com os clusters e o OAuth disponíveis, execute:

```powershell
& "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File 'scripts/infra/restore-test.ps1' -Root 'C:\ics' -Remote
```

O script baixa o dump mais recente de cada banco via `crypt:backups`, confere o SHA-256 do sidecar, restaura em bancos descartáveis e compara tabelas e contagens de linhas com a origem. Os dumps baixados e os bancos temporários são removidos ao final.

O startup-check consulta `rclone about drive:` e o último status de envio. Falha de autenticação/envio ou aviso de uso do client ID compartilhado deixa `C:\ics\ALERTA.txt` e retorna código não-zero; os clusters locais já iniciados continuam disponíveis. Esta instalação usa o client OAuth próprio `ics-rclone` para evitar a retirada do client ID compartilhado durante 2026.

Não use `rclone sync` nem copie `C:\ics\data` enquanto PostgreSQL estiver rodando. Os bancos são restaurados somente de `pg_dump -Fc`; os snapshots SQLite de `C:\ics\state` são feitos por `backup_state.py` com `sqlite3.Connection.backup()`.

## Fontes oficiais consultadas em 2026-12-03

- [Downloads e instalação do rclone](https://rclone.org/downloads/) — executável portátil e hashes oficiais.
- [Google Drive no rclone](https://rclone.org/drive/) — escopo `drive.file` e configuração OAuth. A documentação informa que o client ID compartilhado está sendo retirado durante 2026; se a autorização falhar, o operador deve configurar um client ID próprio antes de repetir o login.
- [rclone crypt](https://rclone.org/crypt/) — criptografia local antes do envio; a senha deve ser preservada fora do computador.
- [rclone copy](https://rclone.org/commands/rclone_copy/) — copia sem apagar arquivos no destino.
- [rclone cryptcheck](https://rclone.org/commands/rclone_cryptcheck/) — compara o conteúdo local com o remote criptografado.

# Política de privacidade — ics-rclone

`ics-rclone` é um cliente OAuth de uso pessoal, usado só pelo dono deste repositório para copiar backups cifrados do próprio computador para o próprio Google Drive (via rclone).

- **Escopo:** `drive.file` — acesso apenas aos arquivos que o próprio aplicativo criou. Nenhum outro arquivo do Drive é lido.
- **Dados:** o conteúdo é cifrado no computador antes do envio (rclone crypt); o aplicativo não coleta, não vende e não compartilha dados com terceiros.
- **Usuários:** não há usuários externos; o aplicativo não é oferecido ao público.
- **Revogação:** o acesso pode ser revogado a qualquer momento em https://myaccount.google.com/permissions.

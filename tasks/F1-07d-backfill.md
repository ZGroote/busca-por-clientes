# F1-07d — Backfill 43 meses (B4) (dono: Gerente Claude; executores T1/T2)
Decisões do Maestro sobre a F1-07c:
1. `estado_em` 416 s para a cidade inteira: **aceito na V1** (uso em lote). Registrado na revisão; otimizar quando o painel precisar.
2. Recortes antigos não saneados: **não escrever código novo para eles.** O B4 baixa de novo esses 4 meses e gera os recortes saneados. Cada recorte antigo é removido pelo StorageManager, com registro no audit (motivo ADR-008), **só depois** de o substituto saneado estar gravado e conferido.
3. 0103 promovida ao LAB pelo Maestro. OPS continua vazio.
## B4 — preparar agora, **iniciar só com meu sinal**
O COLD vai trocar de cliente OAuth (o operador está criando uma chave própria). Com `drive.file`, arquivos criados pela chave antiga ficam invisíveis para a nova. O teste B3 (Municipios.zip 2023-05) será apagado pelo Maestro e refeito no B4.
- Partir de `ics_dev` zerado (drop dos objetos não-extensão + `migrate.ps1 -Env dev`), para que todos os 43 meses, de 2023-05 a 2026-11, sejam importados **e** arquivados, em ordem crescente, com `--arquivar-originais`.
- Falha de upload não pode perder a importação nem travar o mês: o mês é publicado e o arquivamento fica marcado `pendente` no manifesto, com retomada por `--arquivar-pendentes`. Respeitar o backoff do `fetch`/rclone (403 rate limit → espera, nunca rotação).
- Medir e registrar por mês: tempo, bytes baixados, bytes enviados, velocidade de upload, espaço HOT e banco. Pausar se C: < 5 GB (`should_pause`).
- Rodar em segundo plano, retomável depois de reinício (estado em `C:\ics\state\import\dev\`). Relatório ao Maestro **a cada 10 meses** e ao final.

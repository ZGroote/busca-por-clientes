# F1-07d — Revisão da preparação e execução do B4
Gerente Claude, 2026-12-03. Executores: Codex T1 (código), Codex T2 (testes). Contrato: `tasks/F1-07d-detalhe.md`.

## Preparação — aceita com ressalvas
- Suíte rodada por mim: **161 passed, 1 skipped** (manual, agy real). Quebra proposital: 11/11 pegas (falha de escrita ou de finalização derrubando o mês, pendente rebaixado, 3ª tentativa com envio, manifesto sempre `ok`, sha não conferido, não parar após 2 falhas, pausa perdendo progresso, sem bytes enviados, cache somando envio, sem tamanho do banco).
- Chave OAuth nova testada antes do início: `Municipios.zip` 2023-05 (43.436 bytes), tamanho e `sha256` baixado iguais ao stream, sem `.part`.
- Recortes antigos (84, 4 meses) registrados em `C:\ics\state\import\dev\recortes-antigos.json`; remoção por `remover_recortes_antigos.py` (mesma pasta), só com o substituto publicado e lido.

Ressalvas:
1. Chave ou Drive quebrados no meio não param o B4: os meses saem `pendente` e o reenvio exige baixar de novo. Mitigação: vigia no log por "envio pendente".
2. `rclone` travado sem erro travaria o arquivo (sem tempo limite próprio além do do rclone).
3. Processo morto à força (reinício) pode deixar um `.part` no remoto.
4. Falha da Receita no meio de um mês para o bloco (ordem crescente obrigatória).

## Execução
Blocos: 2023-05..2024-02, 2024-03..2024-12, 2025-01..2025-10, 2025-11..2026-08, 2026-09..2026-11. Retomada: `C:\ics\state\import\dev\b4-retomar.txt`.

Primeiro mês (2023-05): publicado; 2.795 s; 5,45 GB baixados e 5,45 GB enviados; 21/21 originais `ok`; envio efetivo 2,56 MB/s (749 s bloqueado no envio); banco 704 MiB; HOT 29 MB. Recortes antigos de 2023-05: 6 removidos (15 idênticos ao novo), registrados em `C:\ics\evidence\dev\audit.jsonl`.

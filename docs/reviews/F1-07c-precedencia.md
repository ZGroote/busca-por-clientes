# F1-07c — Revisão (precedência R12, replay sem rede, arquivamento)
Gerente Claude, 2026-12-03. Executores: Codex T1 (código), Codex T2 (testes). Contrato: `tasks/F1-07c-detalhe.md`.

## Veredito
**Aceito com ressalvas.** B4 não foi iniciado.

## Testes
- Primeiro os testes: no código antigo, precedência deu 5 falhas (a, d, e SQL, e importador, g) e 3 passagens (b, c, f).
- Suíte com 0103, rodada por mim: **151 passed, 1 skipped** (manual, agy real).
- Quebra proposital (17): 14 pegas, incluindo inverter a ordem (quebra (a), (d) e (e)). Sobrevivem:
  1. ordem antiga na confirmação por presença: falta teste do caso retroativo; só atinge a observação que já perdeu;
  2. não conferir o tamanho remoto: redundante com `rclone rcat --size`;
  3. fechar o stdin do rclone em vez de matá-lo: o destino temporário é apagado de todo modo.

## O que foi feito
- **0103** (só `CREATE OR REPLACE`, sem tabela nova): publicação mais recente vence na consulta, na deduplicação e na confirmação por presença. Aplicada em DEV por `migrate.ps1 -Env dev`. LAB e OPS não tocados.
- **Complemento** saneado (`cnpj-v3`).
- **`--from-recorte`**: sem rede, sem construir o `Fetcher`.
- **`--arquivar-originais`**: `rcat` para nome temporário, tamanho conferido, `moveto` para o nome final (acréscimo do T1 ao contrato, aceito).
- **`StorageManager.remove`** com `audit.jsonl` antes de apagar. Nada foi apagado.
- T1 também ajustou a regra de telefone (DDD entre parênteses não engole o número da sala) e protegeu `pack()` contra remoção concorrente.

## Recarga em DEV (`ics_dev` zerado; `--from-recorte` 2023-05..07, 15 min, 0 bytes de rede)
| | 2023-05 | 2023-06 | 2023-07 |
|---|---|---|---|
| Observações novas (B1) | 1.382.424 (1.382.424) | 10.506 (10.506) | **11.276** (11.343) |
| Segundos | 404 | 243 | 247 |
| Presentes | 93.086 | 93.632 | 94.232 |
| Complemento saneado | 7 | 7 | 7 |

- **Os 129 fatos voltam certos**: `estado_em(hoje)` = último dito pela fonte em 118/118 `opcao_simples` e 11/11 `situacao_cadastral`. Em todos os 1.399.464 fatos: 0 divergências.
- Exemplos:
  - CNPJ 27.\*\*\*: maio `04` desde 2021-04-15; julho `08` desde 2020-12-16 → hoje `08`.
  - CNPJ 24.\*\*\*: maio `04` desde 2022-01-13; junho `08` desde 2019-07-30 → hoje `08`.
  - CNPJ 50.\*\*\*, opção Simples: maio não informada; julho `sim` desde 2023-03-23 → hoje `sim`.
- **0 duplicatas** (eram 67); julho tem exatamente 67 observações a menos.
- Complemento: 0 sequências de 11+ dígitos e 0 e-mails; razão social e fantasia idem.
- Banco 710 MB, igual ao B1.

## B3 real (COLD do operador)
`Municipios.zip` de 2023-05, 43.436 bytes: enviado para `crypt:receita/cnpj/2023-05/` durante o streaming, sem gravar em disco. Tamanho remoto igual à listagem; `hashsum sha256 --download` igual ao stream (`31bd3120…85a902`); sem sobra `.part`. Os 100 s foram quase só espera do limite de requisições: **velocidade de envio não medida**.

## Desempenho de `estado_em` (cidade inteira, 1,4 M observações)
**A 0103 deixou a consulta mais lenta.** Mesmos dados, uma medida de cada:

| Caminho | Segundos |
|---|---|
| 0102 inteira (`estado_em` e confirmação antigas, como funções temporárias) | 326 |
| 0103 | 416 (413 em outra rodada) |
| `estado_em` antigo + confirmação nova | 458 |

Cerca de **+28%**, atribuível à `temporal_last_confirmation` nova (chamada por linha, agora com junção a `ingestion_run`); o corpo novo de `estado_em` não é a causa. Os 245 s aceitos para a V1 eram sobre 1,8 M; a B4 terá volume maior que isso. A carga também subiu (404/243/247 s contra 341/206/224 do B1, medidas que não são idênticas: o B2 inclui a leitura dos recortes). **Não otimizado; decisão do Maestro** (aceitar na V1 ou abrir tarefa).

## Ressalvas e pendências antes do B4
1. **Recortes antigos sem saneamento completo, pendentes de substituição no B4** (regenerar do original exigiria download): `receita/sao-carlos/2023-05..07` (complemento cru), o de 2026-11 (nomes e complemento) e os caches em `C:\ics\state\import\dev\`. Remover só com `StorageManager.remove`, depois do B4, motivo ADR-008. Alternativa sem download, se o Maestro quiser: reaplicar a regra sobre o próprio recorte.
2. As observações do DEV recarregado apontam (`evidence_sha256`) para esses recortes crus; remover antes de recriar o banco quebraria a referência.
3. B4 com `--arquivar-originais` precisa partir de banco sem 2023-05..07 publicados: mês já publicado não é baixado, logo não é arquivado.
4. Envio é em série com o download: se o upload for lento, o mês demora mais; ~250 GB de upload além dos ~250 GB de download.
5. `rclone` roda com stderr descartado: uma falha de envio aparece sem o motivo.
6. Cada espera do limite de requisições abre e mata um `rclone` (sem efeito no remoto, mas gera chamadas ao Drive).
7. Falta o teste do item 1 das sobreviventes. Fixos de 10 dígitos seguem nos nomes.

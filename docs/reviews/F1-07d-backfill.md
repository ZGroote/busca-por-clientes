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

Espera por limite (verificado em 2026-12-03 13:19 no registro do `ics.fetch`): 120 requisições `receita_cnpj` nas últimas 24 h = `rpd` da ADR-010. 2023-06 parou após `Estabelecimentos0.zip` (12:25); o importador dorme até a primeira vaga, 04/12 05:48, e segue sozinho. Sem 403, sem envio pendente. Nenhum ajuste de limite.

Meses 2023-05, 06 e 07 publicados (`cnpj-v3`): 93.086 / 93.593 / 94.161 estabelecimentos de São Carlos (41.505 / 41.772 / 42.116 ativos); 2.795 / 2.380 / 3.046 s; 1.382.424 / 10.506 / 11.276 observações novas; banco 704 → 1.144 MiB; nenhum envio pendente, 0 bloqueios. Recortes antigos de 2023-06 (5) e 2023-07 (6) removidos com auditoria.

Troca para `cnpj-v4` (F1-07e + emenda 1) após a publicação de 2023-07 (15:10), cópia congelada `C:\ics\run\b4-v4`. 2023-05..07 ficam sem `dominio_email`.

**Parado em 2023-08 (2026-12-03 15:38), aguardando decisão do Maestro.** `Estabelecimentos6.zip` falha com "Deflate ZIP truncado": a listagem oficial anuncia 57.465.785 bytes (irmãos ~345 MB), o mesmo tamanho e `sha256` em 6 downloads. `Estabelecimentos7.zip` também é curto (242.839.316). A mesma pasta tem `Estabelecimentos6-RF0819000032530.zip` (359.464.210) e `Estabelecimentos7-RF0819000032530.zip` (344.595.997), **não baixados nem verificados**. Sem 403/429/503. Parei de tentar; nada foi substituído ou pulado.

Reinício em 2026-12-03 13:39:47 (ADR-010 revista, pedido do operador): `rpd` 120 → 600; `rpm=1`, `rph=30` e 60 s mantidos. Roda de cópia congelada do `HEAD` (`cnpj-v3`) em `C:\ics\run\b4-v3`, porque a árvore já tinha o `cnpj-v4` não testado. O iniciador `C:\ics\run\b4_run.py` volta a `rpd=120` ao primeiro 429/403/503 (regra testada em configuração temporária). Primeira requisição nova 13:40:48, 0 bloqueios. Retomada: `b4-retomar.txt`.

**Retomada em 2023-08 (2026-12-03 ~16:05), decisão do Maestro (opção A, ADR-010).** Pré-verificação em streaming (`C:\ics\state\import\dev\preflight-2023-08.json`): os dois `-RF` têm zip íntegro, 30 colunas, membro datado de 2023-08-12 e 4.753.435 linhas cada, igual ao mesmo índice em 2023-07 e 2023-09. `cnpj_basico` menor/maior: 00000000–98762883 e 00000000–98819402 (vizinhos: 00000000 até 98764491–99017782). Primeiro/último não discriminam, porque os arquivos não são ordenados; o Maestro aprovou usar menor/maior. `sha256` aprovados `6e05a9aa…a55b` (E6) e `deab45e1…d508` (E7). Originais defeituosos (963.582 e 3.489.176 linhas antes do truncamento, `f355789f…`, `98db5b58…`) arquivados no COLD, sem alimentar o banco. A substituição está presa ao mês, ao nome e ao `sha256`; teste `test_90_adr010` (55 passed no repositório). Presença conferida após publicar 08 e 09: 0 sumiços em todos os pares; aparecimentos 05→06 546, 06→07 600, 07→08 772, 08→09 554. Nada anormal; B4 segue, 0 bloqueios.

## Relatório do bloco 1 (2023-05..2024-02), concluído 2026-12-03 21:44
| Mês | São Carlos | Ativos | Observações novas | Apareceram | Min |
|---|---|---|---|---|---|
| 2023-05 | 93.086 | 41.505 | 1.382.424 | — | 47 |
| 2023-06 | 93.593 | 41.772 | 10.506 | 546 | 40 |
| 2023-07 | 94.161 | 42.116 | 11.276 | 600 | 51 |
| 2023-08 | 94.891 | 42.512 | 109.545 | 772 | 43 |
| 2023-09 | 95.406 | 42.798 | 11.169 | 554 | 47 |
| 2023-10 | 96.140 | 43.258 | 15.177 | 766 | 52 |
| 2023-11 | 96.666 | 43.519 | 11.410 | 565 | 50 |
| 2023-12 | 97.051 | 41.065 | 23.608 | 417 | 50 |
| 2024-01 | 97.523 | 41.340 | 21.747 | 505 | 46 |
| 2024-02 | 98.199 | 41.800 | 14.979 | 705 | 52 |

0 sumiços em todos os pares de meses; 0 bloqueios (403/429/503); 0 envios pendentes; `empresas_ausentes` 0. Banco 1.314 MB, 2.130.784 observações, 194.638 entidades.
- 2023-08 tem mais observações novas por ser o primeiro mês `cnpj-v4` (atributo novo `dominio_email`); inferência, não conferida por atributo.
- 2023-12: ativos −2.454. Transições no dado: 2.593 de `02` (ativa) para `04` (inapta) e 278 para `08` (baixada). Causa na Receita não verificada.
- Execuções `falhou`: 2 e 11 (retomada de mês), 12 e 14 (`ZipError` de 2023-08), 3 (permissão, CNEFE) e 4 (codificação, classificador), as duas últimas refeitas com sucesso.
- **Envio ao COLD é o gargalo** (~2,4 MB/s, 20–40 min dos ~50 por mês) e os originais somam ~5,6 GB/mês: ~240 GB nos 43 meses. **Cota do destino não verificada por mim.**
- Faltam 33 meses, ~28 h no ritmo atual. Bloco 2 (2024-03..2024-12) iniciado em seguida.

**Maestro (2026-12-03):** cota do COLD conferida por ele (`rclone about`: 5 TiB, 75 GiB usados), os ~240 GB cabem; envio mantido como está. A queda de 2023-12 fica registrada como **dado da fonte**, sem tratamento especial; ele supõe ser inaptidão em massa por omissão de declarações (hipótese, não verificada).

## Instabilidade da Receita (2026-12-04, a partir de ~00:00)

Sem 429/403/503; falhas de transporte. B4 (bloco 2) saiu às 00:18 com `exit 1`: `Estabelecimentos0.zip` de 2024-05 falhou nas 3 tentativas no meio do corpo (timeout de leitura / ZIP truncado). A carga do LAB (2026-11) teve 2 timeouts de conexão seguidos (~00:06 e 00:18), com 4 de 10 arquivos em cache. Publicado até 2024-04; nada parcial em disco. Plano aprovado pelo Maestro: relançar o B4 às 01:30; se o primeiro arquivo baixar inteiro, retomar o LAB em seguida; se falhar, parar até 07:00 e tentar uma vez; se falhar de novo, avisar. Sem sondagem extra e sem mexer em timeout ou limite.
Resultado: o relançamento das 01:30 baixou `Estabelecimentos0` de 2024-05 inteiro (500 s); LAB retomado em seguida. A janela de instabilidade foi de ~00:00 a no máximo 01:30.

## Anomalia da fonte em 2024-10 (2026-12-04)

O `Estabelecimentos3.zip` oficial veio com 6.298.367 linhas (os demais, 4.753.435) e repete 7.647 linhas do `Estabelecimentos4.zip` do recorte, idênticas coluna a coluna. A carga falhou ("Conteúdo divergente para a mesma chave no lote 30": o hash de evidência difere por arquivo). Nada publicado; execução marcada `falhou`. 2024-09 não tem repetição. Correção proposta (aguarda commit): linha idêntica conta uma vez e é registrada em `linhas_repetidas_identicas`; mesma chave com conteúdo diferente continua falhando.

### Patch na cópia congelada do B4 (2026-12-04, OK do Maestro)

Só o trecho `establishment_rows` do commit `c6583cd`; versão mantida `cnpj-v4` (só descarta duplicata idêntica, nenhum fato gravado muda). v5 fica para o replay no DEV UTF8.

`C:\icsun4-v4\ics\importers\cnpj.py`
- sha256 antes: `b30641f5b8b8c7d10b48e9e0f4a8d4e858e10acdc1ac7c8a147edcae4bf4a869`
- sha256 depois: `ced3a1b9eda36d1cd8414cd57fbe5621fd6d1ea9a6f68a2b21d223242c063600`

```diff
@@ -1048,9 +1048,20 @@
         (SOURCE, reference, LAYOUT, manifest_hash, run_id),
     ).fetchone()
     def establishment_rows():
+        # A Receita já publicou arquivos sobrepostos (2024-10: Estabelecimentos3 repete linhas do 4).
+        # Linha idêntica conta uma vez e fica no relatório; mesma chave com conteúdo diferente segue falhando.
+        seen = {}
+        report["linhas_repetidas_identicas"] = 0
         for name in ESTAB:
             path, meta = selected[name]
             for row in recorte_rows(path, replay_name=name, email_policy=email_policy):
+                key, content = "".join(row[:3]), hashlib.blake2b("\x1f".join(row).encode("utf-8"), digest_size=16).digest()
+                if seen.get(key) == content:
+                    report["linhas_repetidas_identicas"] += 1
+                    continue
+                if key in seen:
+                    raise ImportErrorCNPJ(f"CNPJ repetido com conteúdo divergente em {name}")
+                seen[key] = content
                 yield row, meta["recorte_sha256"]
 
     rows = establishment_rows()
```

Relançado `--desde 2024-10 --ate 2024-12` a partir do cache.

## 2024-10 publicado, mas a fonte parece incompleta (2026-12-04)

Publicado com `linhas_repetidas_identicas = 7647`. Comparando os recortes de 2024-09 e 2024-10: **5.353 estabelecimentos de setembro não aparecem em outubro** (578 novos), espalhados pelos dez arquivos: 2.988 ativos (`02`), 1.681 baixados (`08`), 672 em `04`, 12 outros; 5.300 de São Carlos. Baixados não saem do cadastro, então isto é defeito da publicação, não mudança real (inferência; a conferir com 2024-11).

Efeito: o importador grava o instantâneo como `cobertura = completa`, e as consultas marcam como `ausente` quem não está em um instantâneo completo. O esquema já aceita `parcial`. Backfill **parado** após 2024-10; nada apagado.

Listagem de `2024-10/` consultada uma vez (2026-12-04, PROPFIND): só os arquivos originais de 2025-05-20, **nenhum republicado** (`-RF`). `Estabelecimentos3.zip` tem 456.504.909 bytes, contra ~337 MB dos demais. B4 retomado só para 2024-11.

### Conferência com 2024-11 (2026-12-04)

Dos 5.353 estabelecimentos ausentes em 2024-10, **5.353 voltaram** em 2024-11 (0 ainda sumidos; os 1.681 baixados também). Entre 2024-09 e 2024-11 nenhuma chave some. 2024-11: 104.601 chaves, 0 linhas repetidas. Defeito isolado em 2024-10; B4 retomado. O `2024-10` no DEV fica como está até o replay no DEV UTF8 (cobertura `parcial`, F1-07g).

## Relatório do bloco 2 (2024-03..2024-12), concluído 2026-12-04

| Mês | São Carlos | Ativos | Observações novas | Apareceram | Min |
|---|---|---|---|---|---|
| 2024-03 | 98.764 | 42.139 | 12.303 | 594 | 49 |
| 2024-04 | 99.463 | 42.578 | 14.615 | 747 | 56 |
| 2024-05 | 100.014 | 42.763 | 12.604 | 595 | 82 |
| 2024-06 | 100.526 | 43.038 | 10.657 | 535 | 48 |
| 2024-07 | 101.190 | 43.397 | 13.746 | 694 | 51 |
| 2024-08 | 102.028 | 43.989 | 16.262 | 869 | 47 |
| 2024-09 | 102.841 | 42.157 | 21.299 | 861 | 51 |
| 2024-10 | 98.081 | 39.609 | 11.592 | 578 | 6 |
| 2024-11 | 103.953 | 42.959 | 12.597 | 5.965 | 47 |
| 2024-12 | 104.554 | 43.340 | 13.111 | 657 | 52 |

Presença: 0 sumiços em todos os pares, **exceto 2024-09→2024-10 (5.353)**, todos de volta em 2024-11 (por isso 5.965 "apareceram"). 0 bloqueios (403/429/503). Banco 1,55 GB; ~6 GB de originais por mês enviados ao COLD.
- 2024-10: publicação defeituosa da Receita (ver abaixo); os 47 min do mês não aparecem porque a retomada saiu do cache. Fica para o replay no DEV UTF8 como `parcial`.
- Interrupções do bloco: instabilidade da Receita (00:00–01:30) e as linhas repetidas de 2024-10.
- Faltam 23 meses (2025-01..2026-11), ~18 h no ritmo atual. Bloco 3 (2025-01..2025-10) iniciado em seguida.

## B4 parado a pedido do operador (2026-12-04, 09:42)

Encerrado logo depois de publicar **2025-01** (relatório `publicado`: 105.009 estabelecimentos de São Carlos, 43.252 ativos, 14.739 observações novas, 0 linhas repetidas); nenhum processo `b4_run` restante. 2025-02 não registrou nenhuma linha no log. O `rc=127` do lançador é o encerramento forçado. 0 bloqueios.

Retomar do cache (Git Bash), restante do bloco 3:

```bash
cd /c/ics/run && PYTHONUTF8=1 "/c/Users/respawn/Desktop/BUSCA POR CLIENTES/.venv/Scripts/python.exe" -B -u /c/ics/run/b4_run.py --env dev --desde 2025-02 --ate 2025-10 --arquivar-originais >> /c/ics/state/import/dev/b4.out 2>> /c/ics/state/import/dev/b4.err
```

Depois: 2025-11..2026-08 e 2026-09..2026-11. Pendente: presença do bloco 3, `rpd` +100 (não alterado; segue 600) e, após publicar 2026-11, `remover_recortes_antigos.py 2026-11` (simulação primeiro).

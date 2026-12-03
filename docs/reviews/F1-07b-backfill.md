# F1-07b — Revisão até o passo B1
Gerente Claude, 2026-12-03. Executores: Codex T1 (código), Codex T2 (testes). Contrato: `tasks/F1-07b-detalhe.md`.

## Veredito
- **Código (A e C): aceito com ressalvas.**
- **B1: executado, os deltas funcionam, mas revelou um defeito no núcleo temporal (F1-06a, que eu mesmo aceitei). Não rodar o backfill completo (B4) antes de corrigi-lo.**

## Código
- Suíte: **131 passed, 1 skipped** (manual, agy real).
- (A) Razão social e nome fantasia saneados antes de qualquer escrita (e-mails e 11+ dígitos → `[REMOVIDO]`; só marcador → `ausencia='removido'`); contagem no relatório; `cnpj-v2` invalida recortes antigos.
- (C) Fixture de Postgres remove processo e pasta mesmo com falha; teste prova que nada sobra; contagem em `%TEMP%` igual antes e depois da suíte. Importador pausa por disco antes de baixar, de gravar e de carregar, e retoma.
- Parte do vazamento de 11,9 GB foi minha: rodei a suíte com `--basetemp="$(mktemp -d)/b"`. Parei de usar. Apaguei mais ~2,8 GB de sobras.
- T2 também corrigiu um teste intermitente em `tests/test_storage_rclone.py` (senha começando com hífen).
- Quebra proposital: sem remoção de e-mail, sem remoção de dígitos, remoção excessiva, fantasia sem saneamento, sem `removido`, sem contagem, sem pausa, continuar após pausa e teardown sem apagar são pegos. Sobrevive só a retirada da 2ª checagem de disco (redundante com a seguinte).

## B1 — `--env dev --desde 2023-05 --ate 2023-07`
`ics_dev` zerado antes (só ele; OPS intocado) e migrado 0000–0102. Início 10:17:51Z, fim 12:31:45Z (**2 h 14 min**), exit 0, três lotes publicados. Layout 30/7/7 colunas aceito nos três meses.

| | 2023-05 | 2023-06 | 2023-07 |
|---|---|---|---|
| Referência | 05-13 | 06-10 | 07-08 |
| Tempo total (s) | 2.065 | 2.985 | 2.982 |
| — download+filtro (s) | 1.724 | 2.779 | 2.759 |
| — restante, carga (s) | 341 | 206 | 224 |
| Bytes trafegados (GB) | 5,45 | 5,49 | 5,52 |
| Presentes | 93.086 | 93.632 | 94.232 |
| — em São Carlos | 93.086 | 93.593 | 94.161 |
| — fora (R8, acompanhados) | 0 | 39 | 71 |
| Ativos / baixados | 41.505 / 40.041 | 41.772 / 40.355 | 42.116 / 40.645 |
| Observações novas | 1.382.424 | **10.506** | **11.343** |
| Apareceram | — | 546 | 600 |
| Sumiram | — | 0 | 0 |
| Mudaram para fora de 7079 | — | 39 | 34 |
| Nomes saneados (razão / fantasia) | 36.153 / 81 | 35.956 / 83 | 35.737 / 83 |

- Pico de RAM 161 MiB. Empresas ausentes 0.
- Banco ao fim: **710 MB** (observation 635, entity 35, establishment_seen 22); não medi mês a mês. HOT dev 26 MB no total (inclui o recorte antigo de 2026-11); recorte local ~6 MB/mês. C: 24 → 23 GB livres.
- Verificações: 0, como esperado (presença é a verificação, R5).
- Sumiços 0 é coerente com a fonte manter os baixados no arquivo.
- Saneamento: 35.735 das 63.871 pessoas naturais têm o marcador no fim do nome (padrão "NOME CPF" de empresário individual); só 2 não naturais foram tocadas. Em razão social e fantasia no banco: 0 e-mails e 0 sequências de 11+ dígitos.
- Os meses 2 e 3 levaram mais que o 1º no download, não na carga. É consistente com o limite de 30 requisições/h (22 por mês); não medi a espera separadamente.

### Projeção do B4 (estimativa, não medida)
- Tráfego ~250 GB.
- **No mínimo ~8 dias corridos**: 43 meses × 22 requisições = 946, com `rpd=120`.
- Banco ~1,3 GB (sem as duplicatas do item abaixo).

## Defeito: data efetiva que recua deixa o valor velho vigente
`registrar_observacao` e `estado_em` (0102) escolhem pela **maior data efetiva**, não pelo que a fonte disse por último. Quando um snapshot posterior traz outro valor com data efetiva **anterior**, a observação antiga continua ganhando.

- Exemplo real (situação cadastral): snapshot 2023-05 diz `04` desde 2021-04-15; snapshot 2023-07 diz `08` desde 2020-12-16; a consulta devolve `04`.
- Em duas transições mensais: **129 fatos errados** (118 `opcao_simples`, 11 `situacao_cadastral`). Conferido com `estado_em(current_date)`: os 129 diferem do último dito pela fonte, **nenhum** marcado como incerto ou conflito.
- Efeito colateral: como a nova nunca vira vigente, é regravada todo mês (67 observações idênticas já em 2023-07). Em 43 meses isso acumula.
- Nada se perdeu: o que a fonte disse em cada snapshot está gravado com `referencia`.
- A ADR-009 não define esse caso. **Decisão estrutural (Maestro).** Minha recomendação: para a mesma fonte, snapshot posterior com data efetiva anterior é correção da fonte → `registrar_observacao` liga `corrige_id` nas observações que ficaram à frente (migração 0103), com teste do exemplo acima. Vale "a partir da publicação", como R2 já define para correções.
- Meus testes e a revisão por mutação da F1-06a não cobriram datas efetivas recuando.

## (D) Desempenho de `estado_em`
Cidade inteira: **245 s** com 1,8 M observações (2026-11), aceito para a V1 (uso em lote) por decisão do Maestro; otimizar só quando o painel precisar. No B1 (1,4 M), uma chamada filtrada levou 278 s, porque o filtro não reduz o trabalho da função.

## Ressalvas
1. Fixos de 10 dígitos permanecem nos nomes (a decisão diz 11+).
2. `complemento` do endereço não é saneado: 7 estabelecimentos com sequência de 11+ dígitos no B1 (0 e-mails). Decidir antes do B4.
3. O recorte antigo de 2026-11, **sem saneamento**, continua em `C:\ics\evidence\dev` (não apaguei evidência); backups de dev anteriores podem conter os mesmos nomes.
4. Passos B2 (`--from-recorte`) e B3 (`--arquivar-originais`) não foram feitos. OPS intocado.

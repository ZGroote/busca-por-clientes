# F2-05 — Orquestrador do piloto (executor: Pesquisador Codex, conta Codex 1; dono: Gerente Claude)
Liga as peças prontas num comando só. **Não implementa** regra nova: só chama o que já existe.
`scripts/piloto/rodar.py --env lab --amostra C:\ics\run\piloto\amostra.csv [--limite N] [--retomar]`
Para cada estabelecimento da amostra (F2-04):
1. **Candidatos:** reúne as observações já existentes de `site_candidato` (OSM F1-11, Wikidata F1-12) e `dominio_email` (importador), via `estado_em` filtrado (assinatura da 0105). Sem candidato → registra `nao_localizado` e segue.
2. **Verificação:** `check_candidates` (F2-02/02b) com o segmento, o CEP e o número do estabelecimento; grava com `record_observations` num `publicar_lote` por execução.
3. **Tecnologias:** `detectar_tecnologias` (F3-01) sobre o HTML guardado, e grava a observação.
4. **Oportunidades:** `ics.oportunidades` (F3-03) por estabelecimento.
5. **Telemetria** (brief §13), por estabelecimento: tempo de cada etapa, requisições, bytes, falha tipada; e no total, o tempo por estabelecimento validado.
Regras:
- **Retomável:** `--retomar` pula quem já foi processado nesta execução (estado em SQLite, em `C:\ics\state\piloto\`); uma queda no meio não refaz requisições.
- Respeita `enabled=false` da fonte `site_estabelecimento`: se estiver desligada, roda só os passos 1 e 4 (modo seco), avisando claramente.
- Falha de um estabelecimento não derruba a execução; vai para o relatório.
- Saída: `C:\ics\run\piloto\resultado.csv` (uma linha por estabelecimento, com estados e ids das observações) e `resumo.json` (contagens por estado, por segmento, telemetria).
Testes: com transporte HTTP falso e Postgres descartável (`_app`): fluxo completo de 3 estabelecimentos (um com site confirmado, um sem candidato, um com site bloqueado por robots), retomada após falha simulada no 2º, modo seco com a fonte desligada. Sem rede real, sem banco real, sem commit.

## Notas do Gerente Claude (2026-12-04, sobre o código atual; valem sobre o texto acima)
- `record_observations` já cria um `ingestion_run` e publica **por URL candidata**. Use-a como está, em vez de um `publicar_lote` único.
- `check_candidates` devolve duas formas: sucesso em `item["result"]`, falha com `observations` no próprio item (sem `content_sha256`). Grave e teste as duas.
- `dominio_email = 'compartilhado'` não é candidato.
- O `estado_em` com filtros só existe com a 0105 (`db/pendentes/`; o LAB tem, o DEV ainda não). Nos testes, aplique-a no banco descartável.
- O `--env` é texto livre (`lab`, `dev`). Não rode contra banco nenhum nesta tarefa.

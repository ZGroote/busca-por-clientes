# F1-07c — contrato (complementa tasks/F1-07c-precedencia.md; leia ADR-009 R12 e docs/reviews/F1-07b-backfill.md)
**Donos.** T1: `db/migrations/0103_*.sql`, `ics/importers/cnpj.py`, `ics/storage.py`. T2: só `tests/`, a partir deste contrato, **sem ler o código novo do T1**. Sem commit, sem tabela nova, sem dependência nova, sem rede da Receita nem Drive real nos testes. Ninguém além do gerente aplica migração ou roda o importador.
**Ordem:** testes primeiro. T1 começa pelos itens B–E; a 0103 (item A) só depois do aviso do gerente de que os testes de precedência estão vermelhos no código atual.

## A. Precedência (0103, `CREATE OR REPLACE`; nada de editar 0100–0102)
Mesma fonte+atributo: entre as observações visíveis e aplicáveis em `data_mundo`, vence a de `publicado_em` mais recente; depois data efetiva (`valido_desde_max`), depois id. Se a vencedora é incerta (R3), os candidatos são ela e a que venceria sem ela; não havendo, `desconhecido`. Entre fontes: inalterado. Vale para `estado_em`, `temporal_last_confirmation` (uma observação posterior só tira a confirmação de snapshots a partir da `referencia` em que ela foi vista) e `registrar_observacao` (compara com a última publicada da mesma fonte; **data efetiva retroativa ou futura não pode causar regravação mensal**). Correções (`corrige_id`) continuam como hoje.
Testes: (a) maio A desde 2023-01, julho B desde 2022-12 → `estado_em(2023-02, hoje)=B` e `estado_em(2023-02, conhecido_ate=junho)=A`; (b) mudança normal para a frente não muda (data anterior à mudança devolve o antigo); (c) A→B→A; (d) retroativo com data incerta devolve os dois candidatos; (e) repetir o valor vigente (inclusive retroativo e com data futura) não grava observação, e o importador não regrava; (f) precedência entre fontes intacta; (g) confirmação por presença: atualidade da vencedora usa os snapshots, e a antiga não perde as confirmações anteriores.

## B. Complemento
Mesma regra `PERSONAL_IN_NAME` na coluna `complemento` (índice 16 de Estabelecimentos), antes de qualquer escrita. `remocoes` ganha a chave `complemento`. `EXTRACTOR="cnpj-v3"`.

## C. `--from-recorte` (sem rede)
- `--env X --from-recorte` + `--mes`/`--desde --ate`; `main(..., from_recorte)` via argv. Não constrói nem usa `Fetcher`.
- Manifesto nacional: o objeto **mais recente** do grupo `receita/manifesto/AAAA-MM` (novo `StorageManager.objects(group)` → hashes em ordem de criação). Manifestos novos passam a trazer `recorte_sha256` por arquivo baixado; nos antigos, usar o `recorte_sha256` do marcador `workdir/<mes>/<nome>.json`. Recorte lido por `storage.get` (integridade conferida). Faltando manifesto, algum dos 21 arquivos ou hash → erro claro, nada publicado.
- Saneamento B + o de nomes reaplicado na leitura, antes do banco (os recortes antigos têm complemento cru). Não regrava recorte no HOT. `evidence_sha256` = hash do recorte guardado. `referencia` = a do manifesto. `ICS_STORAGE_ROOT` permite apontar para o storage de outro ambiente. `bytes_trafegados=0`.
- Mesmas regras de mês já publicado/anterior, snapshot, presença e relatório do caminho com rede.

## D. `--arquivar-originais` (padrão desligado)
- Cada um dos 21 zips é enviado **durante o streaming** por `rclone rcat --size <bytes da listagem> <base>/AAAA-MM/<nome>`, sem gravar o zip no disco. Base: `ICS_ORIGINAIS_REMOTE`, padrão `crypt:receita/cnpj`. Binário: `RCLONE_BIN`, padrão `C:\ics\bin\rclone.exe`. Config: `RCLONE_CONFIG`, padrão `C:\ics\secrets\rclone.conf` (não ler nem imprimir o arquivo).
- Depois do envio: código de saída 0 e tamanho remoto (`lsjson`) igual ao da listagem. Qualquer falha (rclone, parse, rede) → matar o rclone (nunca fechar stdin como se fosse completo), tentar o arquivo de novo no máximo 2 vezes e, persistindo, mês `falhou`.
- Arquivo só está concluído se filtrado **e** arquivado: o marcador guarda `arquivado`; com a opção ligada, cache sem arquivamento é baixado de novo. Relatório: `originais_arquivados` (quantidade) e `originais_bytes`.
- A função que faz o tee deve ser reutilizável para um arquivo avulso (o gerente vai testar o Drive real com `Municipios.zip`).
- Testes: base = pasta local com o rclone real (como em `tests/test_storage_rclone.py`); conferir byte a byte, falha no meio não deixa arquivo remoto e repete, e cache sem arquivamento é refeito.

## E. `StorageManager.remove(sha256, *, motivo)`
Só objeto local sem pacote; motivo obrigatório; acrescenta linha em `<root>/audit.jsonl` (quando, sha256, grupo, tamanho, motivo) **antes** de apagar arquivo e linha do catálogo. Desconhecido ou empacotado → erro. O importador **não** chama isso: nada é apagado nesta tarefa.

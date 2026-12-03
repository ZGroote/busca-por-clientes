# F0-09 — Snapshots históricos da Receita disponíveis? (executor: Bucha Antigravity · revisor: Gerente Claude)
Contexto: ADR-009 — queremos histórico temporal. Se a Receita mantém snapshots mensais antigos, podemos reconstruir São Carlos para trás.
Só pesquisa/listagem — NÃO baixe arquivos grandes.
1. Liste (PROPFIND/listagem) as pastas mensais disponíveis no WebDAV atual da Receita: mês mais antigo, mais recente, lacunas, tamanho total por mês (some do índice, não baixe).
2. Existe arquivo oficial de snapshots anteriores ao formato atual (portal antigo, dados.gov.br, Base dos Dados espelho público gratuito)? Licença e se é gratuito sem conta paga.
3. O layout mudou ao longo do tempo? (compare cabeçalho/colunas lendo só as primeiras linhas em streaming de 1 arquivo pequeno de um mês antigo, ex.: Municipios/Cnaes).
4. Estime custo de backfill para São Carlos: bytes a TRAFEGAR (streaming) por mês × meses; quanto ficaria guardado (recorte só de São Carlos) — se não houver número com fonte, deixe `não verificado`.
Entregue docs/research/receita-historico.md. Ao terminar: maestri ask "Gerente Claude" "F0-09 pronto: <resumo>"

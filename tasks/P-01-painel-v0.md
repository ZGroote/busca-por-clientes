# P-01 — Painel de controle v0, estático e offline (executor: Pesquisador Codex, conta Codex 1; dono: Gerente Claude)
Brief §16. A v0 é **um HTML gerado por script**, sem servidor, que abre direto no navegador e não pesa no PC (o operador continua usando o computador normalmente).
`scripts/painel/gerar.py --env lab|dev [--piloto C:\ics\run\piloto]` → `C:\ics\run\painel\index.html`, **fora do repo** (tem dados de empresas).
Leitura **somente** como `_app`, via `estado_em` filtrado (assinatura da 0105); nenhuma escrita no banco.
## Seções da v0
1. **Visão geral:** estabelecimentos identificados (ativos, elegíveis), investigados (com verificação de site), com oportunidade; data do snapshot e "conhecido até".
2. **Cobertura por categoria e por região:** tabela por segmento e por setor censitário/bairro declarado (contagem, % com site confirmado, % investigados). Reaproveite o mapa offline de `docs/mapa/index.html` (setores, sem tiles externos) colorido por cobertura.
3. **Oportunidades:** lista filtrável (segmento, categoria, confiança, prioridade) com todos os campos do §10 e link para a ficha.
4. **Ficha do estabelecimento:** identidade, endereço e geo (com o nível de casamento), segmento, as 4 dimensões do site, tecnologias, oportunidades, e as **evidências individuais** (URL, data, fragmento, sha256), cada uma com o seu estado (§9).
5. **Comparação:** escolher 2 a 4 estabelecimentos ou 2 regiões, lado a lado.
6. **Qualidade:** distribuição dos estados §9 por atributo; métricas do piloto (de `metricas.py`) quando existirem.
7. **Operação:** telemetria do `resumo.json` do piloto (tempo por etapa, requisições, falhas tipadas), estado da fila (`task_queue`), consumo de recursos (requisições por fonte do `fetch.sqlite3`, uso de disco HOT).
8. **Protocolos:** o conteúdo de `config/protocolos.toml` e `config/oportunidades.toml`, legível.
Filtros no cliente (JS puro, sem bibliotecas nem CDN), dados embutidos com o mesmo cuidado de escape da F2-03 (`_safe_json`, `textContent`).
## Fora da v0 (registrar como pendente)
Controle de pausa e retomada, limites configuráveis pelo painel e agentes ativos: exigem um servidor local com escrita, o que é uma decisão do Maestro.
## Testes
Postgres descartável com 5 estabelecimentos inventados, cobrindo todos os estados; o HTML gerado contém as seções; nada de `innerHTML` com dado; um nome com `</script>` e aspas não quebra a página. Sem rede, sem banco real, sem commit.

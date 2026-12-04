# F2-02d — Orçamento por domínio em janela (executor: Pesquisador Codex; dono: Gerente Claude)
Pedido do Maestro (2026-12-04). Hoje `site_domain_state.pages` é um contador vitalício: um domínio verificado nunca mais pode ser visitado, o que impede a reverificação (fase 6).
1. `janela_orcamento_dias` em `[sources.site_estabelecimento]` (padrão 30), lido por `_configured()`. O `max_pages` vale **por domínio dentro da janela**.
2. **Atenção:** o estado atual não tem data por página (só total e `last_at`). Registre cada página com data numa tabela nova e conte dentro da janela; **não apague** o histórico nem a linha existente. Migração do que já existe: as páginas antigas contam na data de `last_at` (conservador).
3. Testes: o orçamento esgota dentro da janela e renova depois dela (relógio injetado/simulado); estado antigo (sem a tabela nova) continua contando; duas instâncias não estouram o limite.
Pode acrescentar a chave no `config/sources.toml` (só ela; `enabled` continua `false`). Sem rede, sem banco real, sem commit.

# F2-02b — Verificador procura os sinais dos protocolos (executor: Pesquisador Codex, conta Codex 1; dono: Gerente Claude; o Gerente Codex não mexe em site_verifier.py enquanto isso)
Dependência do motor F3-03: sem isto, o motor não gera nada com dados reais.
1. O verificador lê de `config/protocolos.toml` as funcionalidades esperadas para o **segmento do estabelecimento** (catálogo, tour, resultados, cardápio etc.) e procura os sinais declarados ali, além de agendamento, loja e pedido. Reaproveite `ics/tecnologias.py` e `config/site_platforms.toml`; não crie um terceiro lugar com padrões.
2. `site_funcionalidades.valor` passa a ter `funcionalidades_procuradas` (a lista exata do protocolo), `paginas_prioritarias_lidas` (URLs lidas e quais categorias prioritárias foram encontradas: contato, sobre, termos, privacidade, serviços, produtos) e `versao_protocolo`.
3. **Reextração offline:** a função de análise roda sobre o HTML integral guardado (ADR-012, emenda 1), sem rede, e regrava a observação com a nova versão do extrator. Assim, se um sinal faltar depois do piloto, não é preciso coletar de novo.
4. Testes: segmento com funcionalidade encontrada, procurada e não encontrada, e não procurada; reextração a partir de um HTML guardado, com a mesma URL candidata no valor.
Sem rede, sem banco real, sem commit.

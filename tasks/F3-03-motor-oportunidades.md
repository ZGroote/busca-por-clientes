# F3-03 — Motor de oportunidades v0, determinístico (executor: Pesquisador Codex, conta Codex 1; dono: Gerente Claude)
Brief §10. Ele relaciona o que foi **observado** com hipóteses de oportunidade. Não é previsão de venda.
## Entradas (só observações já existentes, via `estado_em` filtrado)
`segmento` e `relevancia` (F1-09); as 4 dimensões do site (F2-02); `site_tecnologias` (F3-01); `config/protocolos.toml` (F3-02: funcionalidades esperadas por segmento e a lacuna que vira oportunidade).
## Regras (`config/oportunidades.toml`, uma regra por lacuna)
Cada regra declara: `segmentos`; `condicao` (combinação de estados observados, por exemplo "titularidade ∈ {confirmado, provável} E pedido ∉ funcionalidades"); `categoria`; `descricao` (modelo com variáveis); `beneficio_potencial` (texto qualitativo); `complexidade` (baixa/média/alta); `solucoes_existentes`; `requer_validacao_humana`.
## Saída por estabelecimento × oportunidade
Todos os campos do §10. **Confiança** = derivada dos estados das evidências (todas confirmadas → alta; alguma provável → média; ausência observada só numa coleta → baixa), por fórmula escrita no TOML. **Prioridade de investigação** = relevância × confiança, com pesos no TOML. As **evidências** são referências às observações (ids), não texto copiado.
## Regras inegociáveis
- **Ausência de evidência ≠ evidência de ausência**: "sem canal de pedido" só vale se o site foi verificado (`disponibilidade` confirmada) **e** as páginas prioritárias foram lidas. Se o site não foi verificado, **não** gera oportunidade; vira `nao_verificado`.
- Proibido inventar faturamento, orçamento, intenção de compra ou probabilidade de contratação, e proibido qualquer campo desse tipo.
- Sem site candidato não é oportunidade "precisa de site": é estado `nao_localizado`, com prioridade de investigação manual.
## Entrega
`ics/oportunidades.py`, `config/oportunidades.toml` com as regras dos 7 exemplos do brief que forem observáveis hoje (os que exigem observar identidade visual ou 3D ficam marcados `nao_observavel_ainda`), e `tests/test_oportunidades.py` com fixtures inventadas, incluindo os casos de ausência. Sem banco real, sem rede, sem commit.

# F3-03 — Revisão (Gerente Claude, 2026-12-03)

**Rodada 1: devolvida.** Contrato do §10, evidência por id e cobertura obrigatória estão certos; nenhum campo de dinheiro ou intenção. Problema central: afirma ausência do que ninguém procurou.
1. O verificador (`ics/site_verifier.py`) só procura `agendamento`, `loja` e `pedido`. As regras pedem `agenda`, `resultados`, `catalogo`, `tour`. Assim, `agendamento` encontrado ainda conta como "sem agenda", e "sem catálogo/tour/resultados" é sempre verdade. Exigir em `site_funcionalidades.valor` a lista `funcionalidades_procuradas`; funcionalidade ausente fora dela → `nao_verificado`.
2. Mapa de nomes no TOML (`agendamento` → `agenda`), aplicado a procuradas e encontradas.
3. Estabelecimento só com `dominio_email` (não `compartilhado`) tem candidato: `nao_verificado`, não `nao_localizado`.
4. Testes: um com a saída no formato real do verificador (sem `paginas_prioritarias_lidas` e sem `funcionalidades_procuradas`) → nenhuma oportunidade; um com `agendamento` encontrado → regra de barbearia não dispara.

**Dependência (F2-02, fora desta tarefa):** o verificador ainda não grava `paginas_prioritarias_lidas` nem `funcionalidades_procuradas`, e não aplica os sinais de `config/protocolos.toml`. Até isso existir, o motor não gera oportunidade com dado real.

**Rodada 2: aceita.** Sondagens: agendamento encontrado não dispara; funcionalidade não procurada → `nao_verificado`; procurada e ausente → oportunidade. 22 testes. A dependência na F2-02 continua.

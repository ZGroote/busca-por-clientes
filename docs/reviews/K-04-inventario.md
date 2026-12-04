# K-04 — Revisão (Gerente Claude, 2026-12-04): devolvida
Bom: orçamento próprio com intervalo compartilhado, mesmo domínio (inclusive em redirecionamento), modo seco, cobertura conservadora.
Corrigir:
1. Falsos positivos (sondados): "Nosso site está em construção" → `em_execucao`; "crédito aprovado" → `aprovado`; "corretor licenciado" → `licenciado`. Exigir contexto de empreendimento/obra ou ignorar essas frases (lista em `config/`, não no código). Cuidado igual com "financiamento aprovado" e "página em construção".
2. Expressões que faltam: "breve lançamento" → pré-lançamento (hoje `lancamento`); "em obras" → em execução; "pronto para morar" → concluída.
3. Evidência: o trecho é só a expressão achada; assim o operador não distingue os casos acima. Guardar a **frase** que a contém (até 160 caracteres), sem e-mail, telefone ou nome de pessoa; teste com "Fale com o corretor João da Silva. Obras em andamento." e "Corretora Maria Souza: tour 3D". Se não der para garantir a remoção de nome, descarte a parte da frase com a pessoa.
4. Dizer no relatório: a página não é guardada, então o `sha256` não permite reconferir; armazenamento fica para o orquestrador (não implementar agora).
5. Teste: bloco `[sources.site_inventario]` ausente = desligado, zero requisições.

## Correção: aceita (2026-12-04)
Sondados os 3 falsos positivos, as expressões novas e 5 frases com nome, telefone e e-mail: sem falso positivo e sem dado pessoal no trecho. 77 testes (inventário e verificador) passam.
**Limites:** o trecho às vezes encolhe até a expressão (preferiu-se perder contexto a guardar nome); a página não é guardada, então o `sha256` não permite reconferir (decidir no orquestrador); descoberta só por rotas configuradas; não testado em site real.
**Pendente do Maestro:** bloco `[sources.site_inventario]` (`enabled=false`, `max_pages=12`, janela 30 dias, demais valores iguais aos do verificador).

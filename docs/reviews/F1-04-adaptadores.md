# F1-04 — Revisão dos adaptadores
Gerente Claude, 2026-12-03.

## Rodada 1 — **devolvido**
Testado: `tests/test_providers.py` → 10 passed, 1 skipped. Duas chamadas reais de `agy` em diretório vazio.

**Bloqueantes**
- **A1.** `config/providers.toml` usa `gemini-3.6-flash-medium`, que não existe: `agy` responde `"status":"ERROR" ... is not recognized`. Toda execução real viraria `ProviderUnavailable` e a tarefa ficaria na fila para sempre. Usar um id de `agy models` (testei `gemini-4-hydrogen-low`: `SUCCESS`, `response`, `usage` com `input_tokens`, `output_tokens`, `thinking_tokens`, `cache_read_tokens`, `total_tokens`). Qual é o mais leve: não verificado.
- **A2.** Erro de configuração (modelo inválido) não pode ser indistinguível de provedor fora do ar. Erro tipado próprio.
- **A3.** `agy` avisa: `--mode plan has no effect while slash command expansion is disabled`. O adaptador não restringe ferramentas e vai receber conteúdo externo (§14). Remover o par inútil, passar `--sandbox` e dizer no relatório o que o sandbox realmente impede (testado ou `não verificado`). Nunca `--dangerously-skip-permissions`.
- **A4.** `agy` herda o diretório atual (o repo): lê arquivos e instruções do projeto. Rodar com `cwd` em diretório temporário vazio.

**Menores**
- **A5.** Prompt vai na linha de comando (limite do Windows, cerca de 32 mil caracteres): `OSError` vira "provedor indisponível". Rejeitar prompt grande com erro próprio.
- **A6.** ADR-007 pede limite de tentativas e registro de uso. Não há. Declarar quem faz cada um (fila / `ics.usage`) em uma linha no docstring do registry; não implementar fila agora.

**Observação para a telemetria:** a chamada trivial custou 25.355 tokens de entrada e 2 de saída em diretório vazio.

## Rodada 2 — **código aceito; BLOQUEADO para conteúdo externo**
A1–A6 conferidos; 12 passed, 1 skipped. Chamada real pelo adaptador funcionou (`usage` presente).

**S1 (testado).** O `agy` lê arquivo fora do diretório de trabalho, por caminho absoluto, apesar de `--sandbox` e `cwd` vazio. Usei um arquivo-isca no meu scratchpad: o conteúdo voltou na resposta (27.813 tokens de entrada, 238 de saída). Repetido com `--settings` contendo `allowNonWorkspaceAccess:false` e `permissions.allow:[]`: leu de novo (27.810 / 272).
- A configuração global do usuário tem `allowNonWorkspaceAccess: true` e 29 permissões liberadas (lido). Se é essa a causa: não verificado.
- Consequência: texto malicioso de um site pode fazer o modelo ler `C:\ics\secrets` e devolver o conteúdo (§14, regra 10). Não testei escrita, execução de comando nem acesso à rede.
- Recomendação: `antigravity` **desabilitado no OPS** para conteúdo externo até haver restrição comprovada por teste com isca (ex.: usuário Windows separado). Muda o estado inicial da ADR-007: decisão do Maestro.

**Consumo das 4 chamadas reais desta revisão:** 0 (modelo inválido) + 25.357 + 28.051 + 28.082 = 81.490 tokens.

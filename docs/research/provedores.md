# F0-06 — Limites dos provedores, Maestri e medição de tokens
Gerente Claude. Acesso a todos os links: **2026-12-03**. **[T]** testado nesta máquina · **[L]** lido. Páginas web foram lidas por subagente de busca; itens "(resumo)" vêm de resumo automático de página, não de citação literal.

## 1. Provedores
| | Automação por outro programa | Limites publicados | Tokens por sessão |
|---|---|---|---|
| **Claude Code** (2.1.335 [T]) | **Não verificado se a nossa orquestração é permitida.** | "five-hour session limit and a weekly limit", sem números, compartilhados com o claude.ai [L, A3] | `/usage` [L, A4; T]; JSON do `-p` [T]; transcrições `.jsonl` [T]; OpenTelemetry [L, A5] |
| **Codex CLI** (0.172.0 [T]) | **Não verificado** para login ChatGPT. | Plus: janela de 5 h, possíveis limites semanais, faixas por modelo [L, O4, resumo] | `codex exec --json` (flag existe [T]; evento `turn.completed.usage` [L, O2, resumo]); rollouts `.jsonl` [T]; OTel [L, O5, resumo] |
| **Antigravity** (`agy` 1.5.22 [T]) | **Permitido** para o CLI não modificado em headless. | Pro: renova a cada 5 h até o teto semanal; sem números, sujeito a mudança [L, G3] | `--output-format json` traz `usage` [L, G4]; logs locais têm `input_tokens`/`output_tokens` [T] |

- **Claude.** Os Termos de Consumidor (vigência 2025-10-08) proíbem acesso "through automated or non-human means, whether through a bot, script, or otherwise", salvo por API Key ou onde a Anthropic "explicitly permit" [L, A1]. A página legal do Claude Code diz que o OAuth de assinatura é para "ordinary use of Claude Code", que os limites supõem "ordinary, individual usage", e não trata de scripts nem de Claude Code acionado por outro programa [L, A2]. **Isso atinge o arranjo atual (Maestri digitando em terminais): decisão do operador.**
- **Codex.** A documentação apoia `codex exec` em scripts e CI; recomenda API key para automação e trata login ChatGPT como opção avançada em runner confiável [L, O2/O3, resumo]. Os termos proíbem extração programática, contornar limites e compartilhar conta [L, O1]; não dizem se um orquestrador local se enquadra.
- **Antigravity.** Termos §6 e FAQ permitem `agy -p`, inclusive "as a tool or subagent from another harness"; proíbem usar o token OAuth fora do runtime, usar o harness como proxy de modelo e compartilhar/agrupar cotas entre usuários [L, G1/G2].
- **Duas contas Claude e duas Codex.** Os termos vedam compartilhar a conta [L, A1, O1]. Alternar contas para fugir de cota já é proibido (AGENTS 7). Se duas contas da mesma pessoa são permitidas: não verificado.

**Visto no `/usage`** [T] (`claude -p "/usage"` pelo PowerShell; 0 turnos, 0 tokens): sessão 9% e semana 27% usadas, horários de renovação e composição aproximada "on this machine only". Dá percentual do plano, **não** tokens por tarefa. `/cost` não foi testado de forma válida. Em Git Bash, `/usage` vira caminho de arquivo e é cobrado como prompt: as 2 tentativas erradas gastaram ~39 mil tokens cada (somando cache), no modelo padrão Opus.

## 2. Maestri (`maestri help` [T])
**Útil:** `ask` / `ask --batch` (paralelo) / `check`; `routine` (`--every`, `--daily`, `--weekly`, `--once`, `--pre-run`); `floor` (canvas separado com git worktree) e `floor status` (qualquer terminal); `band`; `recruit --preset --account`; `notify`; `note`.

**Limitações:**
- `routine`, `floor list/create`, `band`, `recruit` exigem modo Maestro; `routine list` e `floor list` foram recusados neste terminal [T].
- `routine` envia comando a um **terminal**: com agente de IA, é automação sujeita à §1. Não usar como fila do OPS; a fila é o Postgres e o agendamento determinístico é do Windows. Se roda com o Maestri fechado: não verificado.
- `floor` isola código, **não** banco, credencial nem SO. O help diz que arquivos não rastreados do térreo são copiados para o floor: **`.env.ops` iria junto** [L, não testado]. Não criar floors LAB/DEV sem resolver isso.
- `ask` devolveu a tela do terminal do destinatário, sem resposta nem confirmação de leitura [T, F0-05]. `check` só mostra a tela visível.
- Nenhum comando de medição de tokens aparece no help [T].

## 3. Como medir tokens por tarefa hoje
1. Registrar por tarefa: agente, modelo, `inicio`, `fim`, session id.
2. Somar o que o provedor gravou na janela:
   - Claude: `$CLAUDE_CONFIG_DIR/projects/<projeto>/**/*.jsonl` (inclui subagentes), campo `message.usage`, **uma vez por `message.id`** [T].
   - Codex: `~/.codex/sessions/AAAA/MM/DD/rollout-*.jsonl`, evento `token_count`; `total_token_usage` é acumulado, então usar a diferença. Também traz `used_percent` das janelas de 5 h e 7 dias [T].
   - Antigravity: `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/chunks/transcript/*.jsonl` [T: campos presentes; soma e duplicação com `transcript_full` não conferidas].
3. Guardar entrada, saída, cache escrito e cache lido **separados**, sem somar entre provedores (no Codex, `cached_input` já está dentro de `input`).
4. Marcar `origem = log_local`. Os formatos de log não são contrato documentado: se o campo sumir, registrar `indisponível`.
5. Uma sessão por tarefa. Com sessão compartilhada, a janela de tempo mistura trabalho e coordenação: marcar como tal.

Dólares do JSON do Claude são preço de lista calculado localmente, não cobrança [L, A4]. Para execuções headless, preferir o `usage` da própria saída JSON. OTel exige coletor ou exportador `console` e fica para depois. Não há script ainda: é a próxima tarefa natural.

## Fontes
- A1 https://www.anthropic.com/legal/consumer-terms
- A2 https://code.claude.com/docs/en/legal-and-compliance
- A3 https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan
- A4 https://code.claude.com/docs/en/costs
- A5 https://code.claude.com/docs/en/monitoring-usage
- O1 https://openai.com/policies/terms-of-use/
- O2 https://learn.chatgpt.com/docs/non-interactive-mode
- O3 https://learn.chatgpt.com/docs/auth
- O4 https://learn.chatgpt.com/docs/pricing
- O5 https://learn.chatgpt.com/docs/config-file/config-advanced
- G1 https://antigravity.google/terms
- G2 https://antigravity.google/docs/faq/
- G3 https://antigravity.google/docs/plans/
- G4 https://antigravity.google/docs/cli/headless/

## Consumo desta tarefa (transcrições locais, parcial: medido antes do relatório final)
| | modelo | entrada | cache escrito | cache lido | saída | minutos |
|---|---|---|---|---|---|---|
| sessão principal | claude-sonnet-5-5 | 20 | 45.370 | 873.406 | 9.591 | 5,7 |
| 2 subagentes de busca | claude-haiku-5-5 | 14 | 217.739 | 188.469 | 25.333 | 2,7 (dentro dos 5,7) |

Fora da tabela: as 2 chamadas `claude -p` erradas da §1 (Opus, cerca de 39 mil tokens cada). As buscas na web podem ter consumo próprio não registrado aqui.

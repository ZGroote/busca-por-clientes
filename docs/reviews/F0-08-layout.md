# F0-08 — Revisão do layout do CNPJ
Gerente Claude, 2026-12-03.

## Rodada 1 — **devolvido**
A entrega foi honesta: 403 registrado, nada marcado como conferido, dados pessoais mascarados. Mas o bloqueio não existe para leitura normal.

**Testado:** `https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf`: `curl -I` (HEAD) → 403; `curl -sSL` (GET, sem trocar User-Agent) → **200**, `application/pdf`, 59.315 bytes, SHA-256 `0a52d6bdfb61a07425e352a0e692932306a5ec9ecad682f5f9e28059e1a5fce0`. Texto sai com `pdftotext -layout` (6 páginas).

**Fazer**
- **L1.** Baixar por GET simples, registrar URL, data e SHA-256; remover o "bloqueio registrado" e o pedido de download manual, mantendo a nota de que HEAD dá 403.
- **L2.** Marcar cada coluna `conferido` (nome e posição batem entre PDF e amostra) ou `divergente`. Incluir o que o PDF diz sobre códigos e domínios.
- **L3.** O PDF traz nome e descrição, **não** tipo nem tamanho: dizer isso e manter tipo/tamanho como `observado na amostra`.
- **L4.** Registrar as divergências: o PDF escreve situação cadastral como `01, 2, 3, 4, 08` e a amostra traz 2 dígitos (`02`, `04`); o PDF fala em "oito primeiros dígitos" e não cobre o CNPJ alfanumérico.
- **L5.** CNPJ alfanumérico: o PDF https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf também responde 200 a GET (14 posições; 12 primeiras com A–Z e 0–9; DV numérico). Citar.

## Rodada 2 — **aceito com ressalvas**
Conferido (testado): SHA-256 do PDF alfanumérico igual (`c59ab587...4835`); leitura própria dos primeiros 64 KB de `Estabelecimentos0.zip` (HTTP 206): 819 linhas, todas com 30 colunas; colunas 4, 6, 7, 11, 12, 19, 20 e 21 sem valor fora do padrão; situações `02`, `03`, `04`, `08`. Ordem dos nomes bate com o PDF.

**O parser está desbloqueado**, com estas ressalvas:
1. Colunas 29–30 vazias nas 819 linhas: a posição só se apoia na ordem do PDF. O mesmo vale para as vazias na amostra de 5 linhas de Empresas (col. 7).
2. O PDF não declara tipo, tamanho, encoding nem formato de data; vêm de amostra. O parser deve rejeitar e contar linha fora do padrão, não ajustar em silêncio.
3. Empresas, Simples, Municípios e CNAEs: não reli os arquivos.
4. §4–5 do documento citam CNPJ completo de 5 estabelecimentos reais. CNPJ de MEI aponta para uma pessoa: mascarar básico e DV antes do commit.

# F3-02 — Revisão dos protocolos por segmento (Gerente Claude, 2026-12-03)

**Rodada 1: sinais e hipóteses aproveitáveis; fontes devolvidas.** 15 arquivos em `docs/research/protocolos/`.
- A maior parte das fontes é a página inicial de uma entidade (sebrae.com.br, abrasel.com.br, agenciasebrae.com.br). Isso não sustenta a afirmação (AGENTS: link da fonte e data).
- Correção: trocar pelo endereço exato da página lida, com o trecho que sustenta; sem página específica, escrever `não localizado` e marcar a importância como "hipótese, sem fonte".
- Domínios de plataformas citados como sinal não foram testados: a F3-01 só afirma o que casar no HTML.
- `industrias` não tem chave em `config/segmentos.toml`: fica fora do TOML até existir.

**Rodada 2: aceita.** Links de página inicial removidos; conferi por HTTP as 29 URLs restantes (2026-12-03): 28 respondem 200; `https://schema.org/BarberShop` dá 404 (o tipo não existe; o executor tinha marcado como não testado). Tirei `BarberShop` do TOML. Não conferi se cada trecho citado está na página. Grande parte da importância dos canais ficou como hipótese sem fonte: o piloto não pode tratá-la como fato.

**Indústria (decisão do Maestro):** segmento `industria` criado em `config/segmentos.toml` v4 (divisões CNAE 10–33, média; só para subclasses sem mapeamento próprio) com protocolo em `protocolos.toml`; sinais de `industrias.md`, não testados em sites reais.

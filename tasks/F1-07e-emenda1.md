# F1-07e — Emenda 1: salvaguardas do domínio de e-mail (DECISIONS, ADR-008, commit db350ca)

Vale para o `cnpj-v4`, ainda não em produção. Não mexer em R12/Simples (tarefa separada). Só `ics/importers/cnpj.py`.

1. **Pessoa natural**: entidade com `pessoa_natural_relacionada` (mesma regra `natural_person(natureza)`) não guarda domínio. Natureza desconhecida (empresa ausente) conta como pessoa natural. Marcador na coluna 27: `@-`; fato com ausência `removido`.
2. **Compartilhado**: domínio (já normalizado) presente em **mais de 3 CNPJs básicos distintos** entre os estabelecimentos do recorte do mês (todos os municípios do recorte; pessoas naturais contam) é compartilhado. Marcador `@*`; fato `dominio_email` com valor `compartilhado`, estado `nao_aplicavel`, sem o domínio. Exatamente 3 não é compartilhado. (1) prevalece sobre (2).
3. **Normalização**: minúsculas, NFC, punycode (codec `idna` da stdlib; label inválido → `@-`); reduzir ao domínio registrável (sufixo público + 1 rótulo) pela lista local `config/public_suffix_list.dat` (já baixada; regras `*.` e `!`; lista lida com UTF-8 e convertida a punycode). Domínio que é só sufixo público → `@-`. Lista ausente/inválida → a carga falha. Provedor gratuito é testado sobre o resultado.
4. **Finalidade**: comentário no código: o domínio serve só para descobrir o site do próprio estabelecimento. Nenhum outro código passa a consumi-lo.
5. **SSRF**: não há verificador de sites; nada a implementar agora. Ele não liga sem bloquear IP privado/loopback/link-local e redirecionamento para eles (com teste).

## Invariantes
- O domínio de (1) e (2) **não pode restar** em recorte arquivado, cache de recorte, manifesto, banco, relatório ou log. Como (1) e (2) só se decidem depois de lidos Empresas e todos os Estabelecimentos do mês, faça uma passada de redação antes de `store_recortes`/manifesto, com `recorte_sha256` recalculado; recortes temporários com domínio não ficam em disco após o mês concluído.
- Retomada (reinício no meio do mês) e `--from-recorte` continuam idempotentes: `@-` e `@*` são preservados; nada de reprocessar mês publicado.
- Relatório `dominios_email`: `mantidos`, `descartados`, `sem_email`, `pessoa_natural`, `compartilhados` (soma = estabelecimentos).
- A parte local nunca é gravada (já vale).

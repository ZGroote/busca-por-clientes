# F1-07e — domínio do e-mail cadastral (ADR-008 emenda 1)
**Donos.** T1: `ics/importers/cnpj.py` e `config/email_dominios_livres.txt`. T2: só `tests/test_importer_cnpj.py`, a partir deste contrato. Sem commit, sem rede, sem banco real, sem dependência nova, sem migração.
**Atenção:** o B4 está em espera e será reiniciado sobre este código. Mexa só no necessário; **não inicie nem pare o backfill**.

## Lista
`config/email_dominios_livres.txt`: um domínio por linha, minúsculas, `#` comenta. Provedores gratuitos e de massa com variantes `.com`/`.com.br` (gmail, googlemail, hotmail, outlook, live, msn, yahoo, ymail, rocketmail, uol, bol, terra, ig, globo, globomail, icloud, me, mac, aol, proton, protonmail, zipmail, r7, oi, superig, ibest, itelefonica, vivo, tim, claro etc.). Arquivo ausente ou vazio → o importador falha ao sanitizar (nunca guarda tudo).

## Sanitização (antes de qualquer gravação em disco)
Coluna 27 do estabelecimento (hoje apagada com 21–26, que continuam apagadas). No recorte ela passa a valer:
- `""` — recorte antigo, e-mail não coletado (v3 ou anterior);
- `"@"` — a fonte não traz e-mail;
- `"@-"` — havia e-mail, descartado (provedor da lista, ou domínio inválido);
- `"@dominio"` — domínio mantido. **A parte local nunca é gravada.**

Domínio: depois do último `@`, sem espaços, minúsculas, sem ponto final; válido = rótulos `[a-z0-9-]` (sem hífen na ponta), ao menos um ponto, TLD só letras (2–24), até 253; com 11 ou mais dígitos seguidos → descartado. Na lista = igual ao domínio ou subdomínio de um deles (`x.uol.com.br`). A função é idempotente: reaplicar sobre `""`, `"@"`, `"@-"`, `"@dominio"` não muda o valor (a releitura do recorte passa por `minimize`); domínio da lista que apareça num recorte vira `"@-"`.

## Fato
Atributo `dominio_email`, fonte `receita_cnpj`, `p_estado='provavel'` (inclusive nas ausências): `"@dominio"` → valor = domínio (sem `@`); `"@"` → ausência `nao_informado`; `"@-"` → ausência `removido`; `""` → **nenhum fato**. Os demais atributos continuam como estão (`confirmado`).

## Versão
`EXTRACTOR = "cnpj-v4"` (invalida o cache de recortes de mês não publicado). Meses já publicados continuam pulados; não reprocessar.

## Relatório
`dominios_email`: contagem `mantidos`, `descartados`, `sem_email` do mês (sem listar domínios).

## Testes mínimos (T2)
parte local nunca aparece no recorte, no manifesto, no banco nem no stderr · telefones/fax seguem apagados · provedor da lista e subdomínio descartados · inválidos e dígitos longos descartados · idempotência pela releitura (`--from-recorte`) · recorte antigo (`""`) não gera fato · os três casos de fato com estado `provavel` · lista ausente falha · versão v4.

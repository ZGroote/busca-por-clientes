# Revisão do Maestro — F2-02 verificador de sites (2026-12-03)
Testes: `test_site_verifier` + `test_storage` + `test_fetch` = 95 passed. O transporte SSRF, a PSL, os limites e redirecionamentos, a descompressão limitada e a expiração com auditoria estão **aprovados**. **Devolvido** por erros de decisão que geram falsos positivos (o risco nº 1 da ADR-012).

Sondagem reproduzível (`analyze_html`):
```
<p>Pagamento processado por PagSeguro Internet Ltda 08.561.701/0001-01</p>
<a href="/x">Todos os direitos reservados</a>
<p>Padaria Sol CEP 13560-000 nº 99</p>
→ cnpjs {'08561701000101'}  features {'agendamento'}  nome_cep True  numero True
```

## Corrigir
1. **Contexto do CNPJ inócuo:** o filtro `\b\d{2}[./]` casa com o próprio CNPJ formatado, então qualquer CNPJ conta. Conta só com rótulo explícito na mesma linha ou na anterior ("CNPJ", "razão social", "CNPJ/MF") **ou** no rodapé (`<footer>` ou o último bloco de texto). Exclua também os intermediários: pagamento, processado por, intermediado por, marketplace, vendido e entregue por, hospedado por, além do que já está em `_CONTACT`.
2. **CEP e número não são comparados:** `name_cep_match` aceita qualquer CEP, e `address_number` aceita qualquer "nº". Receba o `cep` e o `numero` do estabelecimento e compare normalizados. Sem eles, o resultado é `nao_verificado`.
3. **Funcionalidades:** use palavra inteira ("reservados" não é reserva). Link para domínio conhecido de agendamento, pedido ou loja (lista em `config/`) = `confirmado`; palavra-chave só no rótulo ou href local = `provável`.
4. **`JavaScriptRequired` nunca dispara:** `"javascript" in body and not body.strip()` é contraditório. Detecte página com pouco texto visível (por exemplo, < 200 caracteres) e com `<script>` ou `<noscript>` pedindo JS.
5. **Escopo:** remova `select_pilot_sample`, `blind_gold_sheet` e `pilot_metrics` (e os testes deles) deste módulo. A folha cega é a F2-03, do Pesquisador Codex, e a amostra e as métricas serão a tarefa de desenho do piloto, com a população real. Código que não é usado agora não entra.
6. **Prazo total da resposta:** o timeout de 20 s vale por leitura, e um servidor que manda pingando estende a coleta indefinidamente. Ponha um prazo total por requisição (20 s de relógio).

## Mantém
`site_estabelecimento` com `enabled=false`. A tarefa agendada só será instalada quando o piloto for aprovado. Os testes para os itens 1 a 4 usam exatamente a sondagem acima, mais um caso positivo de cada.

## Item 7 (achado do Gerente Claude, 2026-12-03)
`record_observations` grava as 4 dimensões **sem a URL candidata no valor**. Como a deduplicação compara valor + estado por entidade/atributo/fonte (0103), dois candidatos com resultado igual viram uma só observação, presa ao lote da primeira URL, e o segundo site some. Corrigir incluindo a URL candidata (normalizada) no valor de cada dimensão, com um teste de dois candidatos idênticos no Postgres descartável. Obrigatório antes de qualquer execução real.

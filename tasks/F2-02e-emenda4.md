# F2-02e — ADR-012 emenda 4 (executor: Pesquisador Codex; dono: Gerente Claude). Fazer DEPOIS da F2-02d.
**A especificação é a emenda 4** em `docs/DECISIONS.md` (itens 1 a 7). Os critérios congelam depois desta tarefa: não invente regra além dela e das definições abaixo. Com testes, sem commit, sem rede, sem banco real.
## Definições que a emenda não traz (do Gerente; CONFIRMADAS pelo Maestro e registradas na emenda 4)
- **Identificado como responsável:** CNPJ no rodapé, ou precedido de "CNPJ" / razão social. Menção incidental (meio de pagamento, parceiro, texto corrido) não conta, como já hoje.
- **cobertura_ampliada:** página inicial + pelo menos 1 página prioritária lida, nenhum link prioritário sem ler e nenhuma página dependente de JavaScript. Caso contrário, `cobertura_limitada`.
- **nao_avaliavel:** funcionalidade cujo sinal não pode ser avaliado no HTML lido (página dependente de JavaScript, ou item do protocolo sem sinais).
- **robots.txt**, outros 4xx não citados na emenda: não coleta.
## Entregas
1. `ics/site_verifier.py`: titularidade (itens 1 a 5), incluindo número depois de vírgula; o verificador precisa saber a razão social além do nome fantasia e se o candidato veio de domínio declarado não compartilhado (`rodar.py` passa isso). Cobertura e os três estados por funcionalidade (item 6). robots.txt (item 7), com até 5 redirecionamentos e a mesma proteção SSRF. `reanalisar_html_guardado` segue os mesmos critérios. Mude `EXTRACTOR`.
2. `ics/oportunidades.py` (e quem lê `paginas_prioritarias_lidas`: `rodar.py`, `scripts/painel/gerar.py`): ausência só com `nao_detectada` **e** `cobertura_ampliada`, sempre como hipótese com validação humana.
3. **Protocolo genérico** em `config/protocolos.toml` para segmento sem protocolo: contato, WhatsApp, HTTPS, celular (viewport), redes sociais, link do Google Business. `rodar.py` usa o genérico em vez de `None`. Regras correspondentes em `config/oportunidades.toml` (mesmo formato; validação humana).
4. `scripts/piloto/amostra.py`: `--excluir <csv>` tira da população os ids do arquivo (as 20 já usadas: a amostra definitiva não pode contê-las). Registrar no resumo quantos saíram.
## Testes obrigatórios
Quatro fixtures **inventadas** (nomes, CNPJs e endereços fictícios) reproduzindo os casos do piloto:
- imobiliária "E2": domínio declarado + nome distintivo no título + cidade → `provavel`;
- engenharia "Inove": nome empresarial + "Av. Tal, 2700 - sala 03" → `provavel`; só o endereço, sem o nome → não;
- comércio "FS": CNPJ de mesma raiz, outra unidade → `provavel` com `mesma_pj_outra_unidade`;
- contabilidade "Pratika" de outra cidade no domínio do e-mail: sem CNPJ e sem identidade própria declarada → `nao_verificado`; com outro CNPJ como responsável no rodapé → `conflitante`. Só "outra cidade" nunca dá `conflitante`.
Mais: CNPJ idêntico incidental não confirma; robots 404/410 libera, 401/403 bloqueia, 429 respeita Retry-After, 5xx e falha de rede não coletam.
- **conflitante** só com CNPJ de outra raiz identificado como responsável; nome diferente sem CNPJ = `nao_verificado`.

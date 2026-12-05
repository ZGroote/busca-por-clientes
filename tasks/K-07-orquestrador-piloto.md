# K-07: orquestrador do piloto das 3 cidades + canais corporativos (Bucha Codex T1)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler antes: ADR-013 (`docs/DECISIONS.md`), `docs/construtoras/LGPD.md`, `ics/construtoras/inventario.py`, `ics/construtoras/universo.py` (do Gerente Codex: **só ler**), `ics/site_verifier.py`.

## Escrever
`ics/construtoras/piloto.py`, `ics/construtoras/canais.py`, `ics/construtoras/supressao.py`, `tests/test_construtoras_piloto.py`. Pode acrescentar a `inventario.py` **um** gancho opcional (ex.: `ao_ler(url, corpo)`) e a visita à página de contato; nada mais nele. Não editar `config/`, `site_verifier.py`, `universo.py`. Sem dependência nova. Só fixtures inventadas, sem rede. Não commitar.

## Orquestrador (`python -m ics.construtoras.piloto`)
- Entradas: universo em JSONL (campos que `universo.iter_universo` produz) e CSV `cnpj,url,cidade_piloto` de sites candidatos. Cidades: São Carlos, Ribeirão Preto, São Paulo.
- Subcomando de amostra: determinística (semente), estratificada por cidade e `porte`. A sede **não é** o local da obra: registrar isso na saída.
- Titularidade pelos critérios da ADR-012 (reusar o verificador; critérios congelados). Sem `confirmado`/`provavel`: nenhum canal, e o motivo aparece.
- Inventário via `inventariar`. Fonte desabilitada = zero requisições e pendência `fonte_desabilitada` (as duas `site_*` seguem `enabled=false`).
- HTML lido: guardar com `store_site_html` (cifrado, 90 dias) e chamar `expire_site_html` antes de coletar. Falhou guardar: não publicar o resultado daquela empresa.
- Retomável por CNPJ; falha de uma empresa não derruba as outras e entra nas estatísticas.
- Saídas: JSONL no formato abaixo, CSV de revisão e relatório com cobertura **por cidade**: São Paulo tem licenciamento aberto parcial (K-02; **não** implementar a ingestão agora), São Carlos e Ribeirão só site + Receita. O relatório diz isso em cada número de etapa.
- Planilha de gabarito em branco para medir: cobertura, precisão da associação societária, identificação de empreendimentos e acerto de etapa. Não calcular acerto sem gabarito.

## Canais (`canais.py`), sobre as páginas já lidas
- `telefone`: de `tel:` ou da área de rodapé/contato. `email`: só se o domínio for o registrável do site verificado **e** a parte local for genérica (`contato`, `comercial`, `vendas`, `atendimento`, `sac`, `relacionamento`, `faleconosco`); qualquer outro é descartado sem gravar (LGPD.md 2.3). `formulario`: URL da página do mesmo domínio com formulário de contato (nunca enviar).
- Nada de nome de pessoa em nenhum campo. WhatsApp/telefone junto a nome de pessoa ou "corretor": descartar.
- Cada canal: `{tipo, valor, url, data}`.
- MEI e empresário individual (`natural_person`, ver `ics/importers/cnpj.py`) ou natureza desconhecida: nenhum canal.
- Página de contato: só link explícito, mesmo domínio, **dentro** do orçamento de páginas do inventário.

## Supressão (`supressao.py`, LGPD.md seção 3)
SQLite em `C:\ics\state\supressao.sqlite3`, chaves HMAC-SHA256 (CNPJ, raiz, domínio, e-mail, telefone), segredo em arquivo em `C:\ics\secrets\` (caminhos injetáveis nos testes; **não criar o segredo real**). Só acrescenta. Escopo `contato` ou `tudo` (`tudo`: nem visitar o domínio). **Falha fechada:** sem lista ou segredo, não coleta canal. Interface única `suprimido(**chaves) -> None|escopo`.

## Formato `construtoras-v1` (um objeto por linha; K-10 e K-11 consomem)
```json
{"formato":"construtoras-v1","cidade_piloto":"","fontes_etapa":["site","receita"],
 "empresa":{"cnpj":"","razao_social":null,"nome_fantasia":null,"natureza_juridica":null,"porte":null,"uf_sede":null,"municipio_sede":null,"mei_ou_empresario_individual":false},
 "site":{"url":null,"titularidade":"nao_verificado","motivo":null,"cobertura":"limitada"},
 "canais":[],
 "empreendimentos":[],
 "pendencias":[]}
```
`empreendimentos` = itens de `inventariar` sem alteração.

## Testes mínimos
Fonte desabilitada sem requisição; e-mail de outro domínio e e-mail nominal não gravados; MEI sem canal; titularidade não verificada sem canal; supressão aplicada e falha fechada; falha de armazenamento; retomada.

Ao terminar: `maestri ask "Gerente Claude" "K-07 pronta: <resumo, testes, tempo/tokens>"`

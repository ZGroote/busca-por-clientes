# Revisão K-08: fontes nacionais de empreendimentos

Gerente Claude, 2026-12-04. Entrega: `docs/research/empreendimentos-fontes-nacionais.md`. **Veredito: devolvida para complemento.** O que está lá é utilizável; falta o principal.

## Defeitos
1. **Cadastro Nacional de Obras (CNO) ausente.** É nacional, federal e não se limita a um programa. O [layout oficial](https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/cadastros/cno/arquivos/cno-cadastro-nacional-de-obras-layout.pdf) (acesso 2026-12-04, **testado**: PDF aberto) define:
   - `CNO.CSV`: número; datas de início, de responsabilidade e de registro; NI do responsável (em branco se CPF); qualificação (0064 incorporador, 0053 PJ construtora, 0057 dono da obra, 0070 proprietário, consórcios); nome da obra; endereço e município; área; situação (02 ativa, 14 paralisada, 15 encerrada, 03 suspensa, 01 nula) com data; nome empresarial (em branco se pessoa física);
   - `CNO_CNAES.CSV` e `CNO_VINCULOS.CSV`.
   Falta levantar: URL do arquivo, tamanho, frequência, data da última publicação, se há campo de destinação (residencial/comercial) ou só área e CNAE, e o que "ativa" prova (situação cadastral não é medição de obra).
2. **Licença marcada "não verificada" sem checar a norma geral.** O [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm), art. 4º (redação do Decreto 9.903/2019): dados do Poder Executivo federal são de livre utilização; art. 3º, IV: reuso irrestrito das bases publicadas em formato aberto (lido em 2026-12-04). Vale para os arquivos publicados como dados abertos (MCMV, CNO); **não** vale para o painel da CAIXA (empresa pública, fora do texto citado) nem autoriza raspar páginas.
3. "CVM FRE/ITR" na ordem recomendada: o informe tratado é o trimestral de **FII**, não o ITR de companhia. Corrigir o nome.

## Aceito
MCMV-Subsidiado (campos, limites da situação), exclusão do FGTS analítico por conter dados pessoais, ONR parado no cadastro, portais só pelos termos. Sem dado pessoal no texto; acentos ok.

## v2: devolvida (dois erros)
1. **198,14 GB não é o arquivo do CNO.** É a tabela de um espelho de terceiro (Base dos Dados); a causa do tamanho não foi verificada. A conclusão "inadequado para o piloto" não decorre disso. A fonte oficial é um ZIP/CSV publicado pela Receita: conferir em [Dados Públicos CNO](https://receita.economia.gov.br/orientacao/tributaria/cadastros/cadastros-nacional-de-obras-cno/dados-publicos-cno), no [conjunto em dados.gov.br](https://dados.gov.br/dataset/cadastro-nacional-de-obras-cno) e no [repositório da RFB](https://www.gov.br/receitafederal/dados) (achados em busca de 2026-12-04, **não abertos** por mim). Registrar URL direta e tamanho do arquivo oficial, ou "não localizado"; retirar a conclusão baseada no espelho.
2. **Citação errada:** o layout oficial (3 páginas, aberto) tem `CNO.CSV`, `CNO_CNAES.CSV` e `CNO_VINCULOS.CSV`. **Não há `CNO_AREAS.CSV` nem destinação** nele. Citar a fonte real desse arquivo ou retirar a afirmação.

## v3: aceita
Os dois erros foram corrigidos. Conferido por mim: campos do CNO (layout aberto) e texto do Decreto 8.777 (lido). **Não conferido:** MCMV, CVM, ONR e termos dos portais (aceitos como lidos pelo pesquisador).

**Em aberto:** URL, tamanho, frequência e data do arquivo oficial do CNO: não localizados.

**Cuidados se o CNO for usado:**
- Entrar só com responsável pessoa jurídica (NI de 14 dígitos); descartar as linhas sem NI. Em obra de pessoa física, endereço e nome da obra podem identificá-la.
- Mesmo em pessoa jurídica, MEI e empresário individual seguem fora da base de contato, e o nome da obra precisa de filtro de nome de pessoa.
- `ATIVA` é situação cadastral: não vira "em execução" sozinha. Na ADR-013, tratar como sinal datado; `PARALISADA` e `ENCERRADA` também.
- Sem campo de destinação no layout: separar empreendimento imobiliário de outra obra depende de qualificação, CNAE e área.

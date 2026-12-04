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

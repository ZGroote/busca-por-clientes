# K-02 — Revisão (Gerente Claude, 2026-12-04): devolvida para complemento
Correto: termos e automação marcados `não verificado` sem inferir permissão; nada coletado; sem nomes.
Falta o principal para o piloto (nenhum conjunto de dados utilizável identificado):
1. São Paulo: os conjuntos abertos concretos (portal de dados abertos, GeoSampa, relações de alvarás publicadas pela secretaria de urbanismo/licenciamento): URL do conjunto, formato, colunas, atualização, licença.
2. São Paulo: estande de vendas no Código de Obras e onde esse alvará aparece.
3. Diários oficiais de São Carlos e Ribeirão Preto (e o Querido Diário: cobertura das duas cidades, API, termos): se publicam alvarás, loteamentos aprovados, habite-se.
4. Fontes estaduais de SP para parcelamento e condomínios (Graprohab; licenciamento ambiental): o que publicam, formato, termos.
5. Registro de incorporação: o valor "busca simples R$ 7,62" precisa do item e do ano da tabela, ou sai.

## Complemento: aceito com ressalvas (2026-12-04)
Não reconferi as páginas; a pesquisa é de leitura, sem consulta a registros.
- **Utilizável com licença declarada:** só a camada GeoSampa de alvarás de execução **HIS/HMP** (habitação de interesse social/mercado popular, desde 08/2019). É uma fatia do mercado, não o todo.
- **Mais rico, sem licença de reuso clara:** SLC-e no GeoSampa (inclui alvará de **estande de vendas**), consulta por setor/quadra/lote, um a um.
- **Loteamentos/condomínios:** Graprohab (consulta por formulário; identifica empreendimento, proprietário, unidades/lotes). Automação não verificada.
- **CETESB:** não usar para prospecção: a resolução citada veda uso comercial de informação obtida por requerimento.
- **São Carlos e Ribeirão Preto:** nenhuma base utilizável; só consulta manual por número de processo e atos pontuais em diário oficial. Querido Diário sem cobertura confirmada das duas.
- A seção "Recomendação" do relatório ficou desatualizada na última frase (estande e parcelamento foram localizados); vale esta revisão.
**Para o piloto:** com o que há, a descoberta nas 3 cidades depende do universo CNPJ (SPE como sinal) e do site; o licenciamento serve para **confirmar** caso a caso.

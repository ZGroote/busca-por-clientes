# CNO da Receita Federal — verificação de metadados

**Acesso:** 2026-12-04. Escopo restrito a metadados; nenhum arquivo de dados foi solicitado ou baixado. “Lido” significa que a página ou o PDF de layout foi consultado; “testado” significa que uma requisição de listagem foi enviada ao host oficial. A listagem retornou 405. Não foi possível verificar o diretório nem obter o arquivo de dados.

## Resultado executivo

O CNO aparece no catálogo oficial de Dados Abertos da Receita Federal, que o descreve como cadastro de informações de obras de construção civil e seus responsáveis ([Cadastros — RFB](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros), acesso 2026-12-04; lido). O catálogo remete ao conjunto CNO no dados.gov.br, mas a página requer JavaScript e não expôs, nesta consulta, os recursos ou o URL direto do arquivo ([conjunto CNO](https://dados.gov.br/dados/conjuntos-dados/cadastro-nacional-de-obras-cno), acesso 2026-12-04; lido, conteúdo do recurso não localizado).

**URL direto do arquivo de dados, tamanho compactado, tamanho descompactado, última publicação, `ETag`, `Last-Modified` e suporte a `Accept-Ranges`: não localizados.** A única listagem manual ao host `arquivos.receitafederal.gov.br` foi um `PROPFIND` no caminho oficial `/cno/`; o servidor respondeu **405 Method Not Allowed**. Não repeti a requisição nem tentei nomes de arquivo. Portanto, não há base para afirmar o tamanho ou formato do arquivo de dados.

Há dois documentos oficiais de layout com esquemas diferentes: o PDF do repositório da RFB em gov.br mostra três arquivos (`CNO.CSV`, `CNO_CNAES.CSV`, `CNO_VINCULOS.CSV`), enquanto o documento oficial servido no caminho `/cno/cno-metadados.pdf` também descreve `CNO_AREAS.CSV` e `CNO_TOTAIS.CSV`. O segundo documento não prova que esses CSVs estejam atualmente publicados. A versão/data efetiva do conjunto ao qual cada layout corresponde não ficou identificada ([layout em gov.br](https://www.gov.br/receitafederal/dados/cno-metadados.pdf), acesso 2026-12-04; lido; [layout em arquivos da RFB](https://arquivos.receitafederal.gov.br/cno/cno-metadados.pdf), acesso 2026-12-04; lido).

## Catálogo e arquivos

O catálogo oficial da RFB inclui o Cadastro Nacional de Obras entre seus dados abertos e define o cadastro como contendo informações cadastrais das obras e de seus responsáveis ([Cadastros — RFB](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros), acesso 2026-12-04; lido). O link do item CNO redireciona ao registro do conjunto em dados.gov.br; o conteúdo visível informa que a página depende de JavaScript, sem revelar recurso ou URL de descarga ([registro CNO](https://dados.gov.br/dados/conjuntos-dados/cadastro-nacional-de-obras-cno), acesso 2026-12-04; lido).

O PDF de layout disponível no repositório gov.br enumera `CNO.CSV`, `CNO_CNAES.CSV` e `CNO_VINCULOS.CSV`. Descreve, entre outros campos, o NI do responsável (em branco quando CPF), a qualificação, nome da obra, município/endereço, área total e situação cadastral; CNAES e vínculos são descritos em arquivos próprios ([layout gov.br, pp. 1–2](https://www.gov.br/receitafederal/dados/cno-metadados.pdf), acesso 2026-12-04; lido). Esse PDF não informa URL do pacote de dados, tamanhos, checksum, data de publicação, frequência, licença específica ou protocolo de acesso automatizado.

O documento oficial em `arquivos.receitafederal.gov.br/cno/cno-metadados.pdf` lista cinco arquivos: os três acima, mais `CNO_AREAS.CSV` (categoria, destinação, tipo de obra/área e metragem) e `CNO_TOTAIS.CSV` (contagens por arquivo). Ele confirma que há pelo menos uma descrição oficial de áreas e destinações, mas não resolve se tais arquivos pertencem ao layout vigente nem demonstra que estejam disponíveis para download ([layout RFB em arquivos, pp. 2–3](https://arquivos.receitafederal.gov.br/cno/cno-metadados.pdf), acesso 2026-12-04; lido). A diferença entre os dois PDFs permanece **conflitante/não resolvida**.

## Tamanho, datas e cabeçalhos HTTP

Para o pacote oficial, tamanho compactado e descompactado, data da última publicação, `ETag`, `Last-Modified` e aceitação de `Accept-Ranges`: **não localizados**. Não foi feito `HEAD` no arquivo porque o catálogo consultado não expôs um URL direto confiável; não se inferiu nome ou caminho de dados a partir do nome do PDF. Nenhum `GET`, nem mesmo parcial, foi enviado ao arquivo de dados.

O PDF oficial contém apenas definições do layout, não estatísticas de volume nem uma declaração observada de frequência de atualização ([layout gov.br](https://www.gov.br/receitafederal/dados/cno-metadados.pdf), acesso 2026-12-04; lido; [layout em arquivos](https://arquivos.receitafederal.gov.br/cno/cno-metadados.pdf), acesso 2026-12-04; lido). Frequência declarada e frequência observada do arquivo oficial: **não localizadas**.

## Licença, termos e acesso automatizado

A classificação do conjunto sob “Dados Abertos” é confirmada pelo catálogo oficial da RFB ([Cadastros — RFB](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros), acesso 2026-12-04; lido). Não localizei, nas páginas e documentos acessíveis nesta pesquisa, licença específica anexada ao pacote CNO, termos próprios de redistribuição, limites de requisição publicados ou autorização explícita para coleta automatizada. Esses itens ficam **não verificados**. A consulta a `https://arquivos.receitafederal.gov.br/robots.txt` não foi acessível pelo leitor web; isso não permite concluir o conteúdo da política de robôs nem que ela inexista (acesso 2026-12-04; tentativa de leitura).

O Decreto nº 8.777/2016 institui a Política de Dados Abertos do Poder Executivo federal e prevê, no art. 4º, que dados abertos são acessíveis ao público, legíveis por máquina, em formato aberto e sob licença aberta ([Decreto nº 8.777/2016, texto atualizado](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm), acesso 2026-12-04; lido). A incidência prática dessa regra sobre o pacote CNO específico e eventuais condições adicionais não foi validada por metadado/licença do recurso. Assim, a licença concreta de redistribuição e a política de automação do arquivo permanecem **não verificadas**.

## Requisições diretas ao host de arquivos da Receita

Limite observado: no máximo 10 requisições ao host, espaçadas em pelo menos 60 segundos. O horário exato não foi exposto pelo terminal; registro a data e o método/status disponíveis, sem estimar a hora.

| Data/hora | Método e URL | Status | Resultado |
|---|---|---:|---|
| 2026-12-04; hora exata não disponível | `PROPFIND https://arquivos.receitafederal.gov.br/cno/` (`Depth: 1`) | 405 | Método não permitido. Não foi feita nova tentativa nem sondagem de nomes. |

## Orçamento por host no executor do projeto

O CNPJ está configurado como `[sources.receita_cnpj]`, com `allowed_hosts = ["arquivos.receitafederal.gov.br"]`, `min_interval_s = 60`, `rpm = 1`, `rph = 30` e `rpd = 600` ([`config/sources.toml`](../../config/sources.toml), acesso 2026-12-04; lido). O CNO usaria o mesmo hostname se o URL vier a ser confirmado, mas não existe bloco `[sources.cno]` ainda.

No executor, a reserva e as janelas RPM/RPH/RPD são indexadas por `source_id`: `requests` guarda `source_id`; `_reserve` consulta e limita requisições por essa chave, e usa o `min_interval_s` do bloco da fonte ([`ics/fetch.py`, linhas 233–291](../../ics/fetch.py#L233); leitura do código em 2026-12-04). Portanto, duas fontes com o mesmo hostname **não compartilham nem somam automaticamente** os limites internos; cada uma mantém contadores e intervalo próprios. Se o CNO for configurado separadamente, a operação deverá coordenar seus pedidos com `receita_cnpj` para respeitar o teto por host indicado nesta tarefa; não se deve tratar os limites de cada fonte como orçamento agregado ou autorizar o dobro por soma.

## Proposta para revisão, sem alteração de configuração

O bloco abaixo é apenas proposta. Valores de limite precisam ser definidos após confirmação do URL, da licença e da política de acesso; não habilitar por esta pesquisa.

```toml
[sources.cno]
enabled = false
allowed_hosts = ["arquivos.receitafederal.gov.br"]
rpm = 1
rph = 1
rpd = 1
min_interval_s = 60
timeout_s = 60
max_retries = 0
max_wait_s = 300
user_agent = "ICS/0.0.1"
```

Os números conservadores no bloco não foram publicados pela RFB, não são recomendação oficial nem substituem coordenação por hostname. Antes de uso, deve-se identificar com fonte oficial o URL direto, examinar os termos e implementar/operar o orçamento de forma que CNO e `receita_cnpj` não excedam juntos o limite por host estabelecido pelo projeto.

## Condições de processamento definidas pelo Maestro

- **Somente responsáveis com CNPJ:** o layout gov.br diz que o NI do responsável fica vazio quando se trata de CPF e que o nome empresarial também fica vazio para responsável pessoa física ([layout gov.br, pp. 1–2](https://www.gov.br/receitafederal/dados/cno-metadados.pdf), acesso 2026-12-04; lido). Isso sugere que registros sem NI explícito podem ser filtrados, mas o layout consultado não declara codificação/formato do NI nem validação de CNPJ; a viabilidade de filtrar antes de gravar precisa ser testada com documentação completa ou stream autorizado.
- **Streaming e limite de 1 GB em disco:** como o formato, o tamanho compactado e a possibilidade de processamento progressivo do arquivo oficial não foram localizados, não é possível confirmar se a restrição é tecnicamente realizável. Não assumi que o arquivo é ZIP, nem que possa ser parcialmente baixado.
- **CNO como sinal de obra cadastrada, não de lançamento:** os campos descritos são cadastrais. A Receita descreve o CNO como banco de dados de informações cadastrais de obras e responsáveis ([Cadastros — RFB](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros), acesso 2026-12-04; lido). A fonte não demonstra, por si, lançamento comercial, intenção de compra ou obra fisicamente em atividade.

## Estado de leitura e teste

- **Lido:** páginas oficiais da RFB e dados.gov.br; PDFs oficiais dos dois layouts; Decreto nº 8.777/2016; `config/sources.toml`; trechos relevantes de `ics/fetch.py` (acesso 2026-12-04).
- **Testado:** uma tentativa de listagem WebDAV `PROPFIND` ao diretório oficial `/cno/`, que respondeu HTTP 405. Isso testa o método/caminho de listagem, não a disponibilidade ou o conteúdo de qualquer arquivo de dados.
- **Não testado/feito:** nenhum `GET` de dado, `HEAD` de arquivo de dados, download, cadastro ou login. URL direto, tamanho, atualização, licença específica e automação do pacote continuam sem confirmação.

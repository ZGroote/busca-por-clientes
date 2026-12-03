# F1-11 — Geofabrik e ODbL

Verificação de fontes primárias em 2026-12-03.

## Servidor Geofabrik

- [Download responsibly](https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/): a Geofabrik orienta monitorar o comportamento dos scripts automatizados e recomenda diffs para regiões grandes com atualização diária. A frequência de uma requisição por dia em `config/sources.toml` é limite interno; não significa baixar o PBF completo a cada execução.
- [Detalhes técnicos do servidor](https://download.geofabrik.de/technical.html): instruções de operação do serviço de downloads e de uso responsável. O extrato público estático é publicado para download; não foi encontrada proibição de automação monitorada.
- [Página de downloads Geofabrik](https://www.geofabrik.de/en/data/download.html): informa que os extratos do servidor são gratuitos e licenciados sob ODbL 1.0.
- [Índice do extrato Sudeste](https://download.geofabrik.de/south-america/brazil/sudeste/index.html): lista o arquivo regional `.osm.pbf`. O fluxo usa URL datada, tamanho máximo, contagem e hash; o redirecionamento de `latest` é evitado.

## ODbL 1.0

- [Texto legal, versão 1.0](https://opendatacommons.org/licenses/odbl/1-0/): §§4.3–4.6 definem atribuição, uso público de base derivada e fornecimento de base/alterações legíveis por máquina. §4.5(c) exclui uso interno de “Public Use”. Portanto, uso exclusivamente interno não aciona share-alike; publicar uma base derivada ou uma obra produzida a partir dela pode acionar as condições dos §§4.4 e 4.6.
- [Diretrizes de atribuição OSMF](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines): usa “© OpenStreetMap contributors” como forma de atribuição aceitável e pede link/licença junto à base ou seus metadados.
- A tabela OSM permanece separada do cadastro CNPJ: nenhuma fusão de registros OSM dentro do tipo de entidade da Receita. O recorte e os metadados devem conter atribuição e URL da ODbL. A natureza de futuras publicações da base consolidada exige revisão antes de distribuir.

## Método e limitações

Acesso às páginas acima: 2026-12-03 (lido). A orientação do blog e as regras de licença foram lidas; nenhum contato com a Geofabrik foi feito. `robots.txt` não foi acessado. Um primeiro PBF pode ser automatizado com monitoramento; para atualizações diárias, usar diferenças incrementais em vez de repetir o arquivo regional completo.
- `ics/osm_sites.py` usa `pyosmium` já instalado (`FileProcessor`, índice de localizações em arquivo e áreas); evita binário separado e extrai apenas POIs no bbox. O PBF bruto fica temporário; `--stage-only` guarda somente o recorte reproduzível e o manifesto no StorageManager sem abrir PostgreSQL.
- O recorte exclui `addr:phone` e `addr:email`; o manifesto guarda URL datada, SHA-256 do PBF, data, bytes, versão do extrator, bbox, atribuição e licença. `0203_osm_poi.sql` continua em `db/pendentes/`.
- O casamento combina trigramas de nome, endereço e segmento F1-09 × categoria OSM. Os raios 80/200/500 m e pesos são heurísticas de piloto: 80 m para número exato, 200 m para logradouro e 500 m para CEP, com limiar conservador e estado sempre `provavel`; ainda precisam de calibração com dados reais.
- Testado: fixture PBF sintético, remoção de telefone/e-mail, normalização de URL, casamento exato com segmento e integração PostgreSQL temporária como `dev_app`, incluindo `publicar_lote`, `estado_em` e falha marcada no `ingestion_run`. A amostra sintética foi `AB********0199`, OSM `n/100`, nível `exato`, distância 0 m, score 1,0; não representa empresa real.
- Tentativa de estágio do PBF datado foi interrompida antes de completar: Fetcher registra 1 requisição e 0 bytes; nenhum objeto OSM foi gravado no StorageManager. Não repetir hoje, pois o limite da fonte é 1 download/dia. Nenhum banco de produção foi conectado ou alterado.
- O bbox padrão `(-48.11, -22.18, -47.70, -21.59)` é uma aproximação operacional com folga sobre os extremos municipais levantados. Ainda não foi conferido contra o polígono oficial; validar essa extensão antes de usar o recorte real. A URL oficial da malha municipal IBGE 2022 está em https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2022/ (acesso 2026-12-03).

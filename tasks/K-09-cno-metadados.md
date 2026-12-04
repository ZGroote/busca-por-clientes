# K-09: CNO oficial, só metadados (Pesquisador Codex)

Gerente Claude, 2026-12-04. OK do Maestro. Contexto: `docs/research/empreendimentos-fontes-nacionais.md` e `docs/reviews/K-08-fontes-nacionais.md`.

## Levantar
1. **URL oficial** do arquivo do CNO (Receita Federal). Pista: o CNPJ é servido em `https://arquivos.receitafederal.gov.br/public.php/dav/files/<compartilhamento>/` e listado por WebDAV `PROPFIND` (ver `ics/importers/cnpj.py`, linhas 38 e ~460, só leitura). O CNO pode estar no mesmo servidor, em outro compartilhamento: chegue a ele pelo link publicado em página oficial (gov.br, dados.gov.br). Não adivinhe nem varra identificadores.
2. **Tamanho** do arquivo (compactado; descompactado só se a listagem ou o dicionário informar), data da última publicação e `ETag`/`Last-Modified`, se houver. Aceita `Accept-Ranges`?
3. **Layout e dicionário de dados**: URL, versão, arquivos e campos. Anote diferenças em relação ao layout de 3 páginas já citado.
4. **Frequência de atualização** declarada e observada.
5. **Licença/termos** e qualquer regra de acesso automatizado (robots, limites publicados).
6. **Cota**: o host é o mesmo do `receita_cnpj` (`config/sources.toml`)? Se sim, diga como as duas fontes dividem o orçamento por host, sem somar limites. Verifique no código do executor se o limite é por fonte ou por host (arquivo e linha).
7. **Proposta de bloco** `[sources.cno]` com `enabled = false`, dentro do relatório. Não editar `config/`.

## Limites
- **Só metadados.** Permitido: ler páginas, `HEAD`, uma listagem `PROPFIND`, baixar o dicionário/layout. **Proibido:** `GET` do arquivo de dados, mesmo parcial (inclusive `Range`).
- Poucas requisições ao host da Receita: no máximo 10, com 60 s entre elas; registre cada uma (hora, método, status). 401/403/429/503: pare nesse host e registre.
- Sem cadastro, login ou aceite. Custo zero.

## Condições já definidas pelo Maestro para a futura habilitação (registrar na proposta, não implementar)
- Só obras com responsável **pessoa jurídica** (CNPJ). Nenhuma linha com CPF ou sem CNPJ chega a ser gravada, nem em recorte.
- Processamento em streaming; nunca mais de 1 GB parado em disco.
- CNO é **sinal** na hierarquia da ADR-013 (obra cadastrada, não lançamento).
Diga se alguma dessas condições é difícil de cumprir com o formato publicado (ex.: ZIP que precisa estar inteiro em disco, e com ele as linhas de pessoa física).

## Entrega
Só `docs/research/cno-metadados.md`. Português com acentos. Link e data de acesso em cada afirmação; "não localizado" quando for o caso. Repositório **público**: nenhum nome de pessoa. Não commitar.
Ao terminar: `maestri ask "Gerente Claude" "K-09 pronta: <resumo>"`

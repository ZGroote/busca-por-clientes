# Avaliação do Common Crawl CDX (F0-10 — Parte C)

- **Data de acesso e execução dos testes:** 2026-12-03
- **Objetivo:** Verificar empiricamente se o índice CDX do Common Crawl (`https://index.commoncrawl.org`) responde se um domínio existe e quando foi capturado, medir latência, documentar termos/limites e dar um veredito sobre seu uso para checar a existência de sites sem visitá-los diretamente.
- **Resumo do veredito:** **Usar com limite (como sinal auxiliar positivo, nunca como prova de ausência e nunca para varredura em massa via API online).**

---

## 1. Termos de uso, licença e limites (Lido)

- **Termos de Uso do Common Crawl:** https://commoncrawl.org/terms-of-use *(lido em 2026-12-03)*.
  - Os dados são disponibilizados gratuitamente para pesquisa, educação e inovação, sem exigir login ou chave de API.
  - O Common Crawl **não licencia** o conteúdo de terceiros contido nos arquivos; o usuário é responsável por respeitar direitos autorais, privacidade (ex.: LGPD) e uso lícito.
  - É proibido sobrecarregar ou degradar a infraestrutura pública do Common Crawl.
- **Índice CDX (`index.commoncrawl.org`):** https://index.commoncrawl.org/ e documentação oficial em https://commoncrawl.org/the-data/get-started/ *(lido em 2026-12-03)*.
  - Conexão obrigatória via **HTTPS** (`https://index.commoncrawl.org`).
  - **Rate limiting severo:** o servidor CDX público sofre rate limiting agressivo contra consultas em massa; excesso de requisições gera respostas `503 Slow Down` / `5xx` ou bloqueio temporário de IP. Não há cota numérica fixa garantida publicada — recomenda-se espaçamento (backoff) e baixa concorrência.
  - **Alternativa oficial para alto volume:** em vez de consultar a API CDX em massa, o Common Crawl recomenda baixar os arquivos de índice ou consultar o **Columnar Index (Parquet)**:
    - Via **HTTPS/CloudFront (`https://data.commoncrawl.org/`)**: **não exige autenticação** (acesso público direto via HTTP/DuckDB/wget) *(lido em 2026-12-03 em https://commoncrawl.org/the-data/get-started/)*.
    - Via **AWS S3 (`s3://commoncrawl/`)**: **exige credenciais AWS autenticadas** (acesso anônimo `--no-sign-request` é bloqueado pelo Common Crawl) *(lido em 2026-12-03 em https://commoncrawl.org/blog/aws-s3-access-changes e https://registry.opendata.aws/commoncrawl/)*.
    - Atenção à regra 9 do `AGENTS.md`: o disco C: tem ~20 GB livres, então qualquer uso futuro do índice colunar precisaria ser via leitura remota filtrada ou streaming, sem baixar arquivos > 1 GB localmente.

---

## 2. Teste empírico na API CDX (Testado)

- **Data/hora do teste:** 2026-12-03 (~13:21 BRT)
- **Total de requisições enviadas:** **7** (limite da tarefa: máximo 20), espaçadas por **2,5 segundos** entre si, sem login e com `User-Agent` identificável.
- **Endpoint de coleções:** `https://index.commoncrawl.org/collinfo.json`
  - **Status:** `200 OK` | **Latência:** `637,0 ms`
  - **Coleções listadas:** `130`
  - **Coleção mais recente testada:** `CC-MAIN-2026-47` (*November 2026 Index*) → `https://index.commoncrawl.org/CC-MAIN-2026-47-index`
- **Parâmetros da consulta por domínio:** `?url=<dominio>&matchType=domain&output=json&limit=3`
- **Domínios testados:** 5 domínios públicos conhecidos não ligados a São Carlos + 1 controle negativo (domínio inexistente).

### 2.1 Resultados medidos

| # | Domínio testado | HTTP Status (CDX) | Latência (ms) | Registros retornados | Exemplo de timestamp capturado | Status HTTP original capturado |
|---|---|---:|---:|---:|---|---|
| 1 | `uol.com.br` | `200` | `6.680,3` | 3 | `20261110182827` (2026-11-10) | `301` |
| 2 | `magazineluiza.com.br` | `200` | `7.924,3` | 3 | `20261113235819` (2026-11-13) | `200` |
| 3 | `unicamp.br` | `200` | `7.545,4` | 3 | `20261118074419` (2026-11-18) | `200` / `301` |
| 4 | `boticario.com.br` | `200` | `3.693,2` | 3 | `20261115154006` (2026-11-15) | `200` / `301` |
| 5 | `ifood.com.br` | `200` | `10.232,5` | 3 | `20261109030651` (2026-11-09) | `403` |
| 6 | `dominio-inexistente-teste-ics-2026.com.br` *(controle negativo)* | `404` | `5.043,1` | 0 | — | — |

### 2.2 Observações técnicas do teste (Testado)

1. **Responde se existe e quando foi capturado?** **Sim.** Para os 5 domínios reais, o CDX retornou NDJSON contendo `url`, `timestamp` (`YYYYMMDDHHMMSS`), `status` (código HTTP recebido pelo `CCBot` na época da captura) e `mime`. Para o controle negativo, retornou HTTP `404`.
2. **Latência alta:** entre **3,7 s e 10,2 s** por consulta (média de **~6,85 s** nas 6 consultas de domínio, sem contar o intervalo de 2,5 s de cortesia). Com espaçamento de 2–3 s, o throughput prático é de ~6 domínios por minuto (~50 minutos para 300 domínios, assumindo zero erros `503`).
3. **Sinal mesmo quando o site bloqueia o crawler:** no caso de `ifood.com.br`, o site retornou `403` ao `CCBot`, mas o índice CDX ainda registrou a URL e o timestamp da tentativa (`2026-11-09`). Isso confirma que o domínio existia naquela data, mas **não** confirma o conteúdo da página.
4. **Bloqueios durante o teste:** nenhum (`0` erros `403`/`429`/`503` nas 7 requisições).

---

## 3. Veredito: serve para checar a existência de um site sem visitá-lo?

**Veredito: `usar com limite` (sinal auxiliar de descoberta/histórico, NÃO substituto de verificação direta).**

### Por que serve (pontos positivos)
- **Custo zero e sem login** para consultas pontuais e espaçadas na API CDX (`index.commoncrawl.org`), lembrando que os termos do Common Crawl não licenciam conteúdo de terceiros e exigem respeito à legislação aplicável (ex.: LGPD e direitos autorais).
- Permite confirmar **indício positivo de existência histórica/recente** de um domínio e a **data da última captura** sem fazer requisição direta ao servidor da empresa.
- Útil para verificar se um domínio antigo/suspeito já teve conteúdo no passado (ex.: distinguir `desatualizado` de `não localizado`).

### Por que NÃO basta sozinho (limitações críticas)
1. **Cobertura incompleta para PMEs locais:** o Common Crawl prioriza domínios com maior relevância/links na web; pequenos estabelecimentos de São Carlos (barbearias, restaurantes, clínicas locais) frequentemente **não** aparecem em um crawl específico mesmo tendo site ativo. Logo, `404` no CDX **nunca** prova que o site não existe (`não localizado` ≠ inexistente).
2. **Defasagem temporal:** o índice reflete a data do crawl (ex.: novembro/2026), não o estado atual. Um site pode ter saído do ar ou virado *parked domain* após a captura.
3. **Sem validação de identidade (CNPJ/endereço):** o índice CDX traz apenas metadados da URL (`url`, `timestamp`, `status`, `mime`), não o HTML. Para confirmar que o domínio pertence ao estabelecimento certo (evitar homônimo/franquia), continua sendo necessária uma verificação de conteúdo (no site próprio ou via WARC).
4. **Latência e rate limit:** ~6–10 s/req + risco de `503` inviabilizam usar a API CDX online como etapa obrigatória em larga escala. Para o piloto de 300, se usada, deve ser apenas **fallback pontual** (espaçado >= 2–3 s, com backoff exponencial em `503`).

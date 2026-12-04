# C0 — Ciclo zero no LAB (Gerente Claude, 2026-12-04)

Rodado de ponta a ponta no LAB com 2026-11. **O verificador não rodou.** A amostra é **provisória**: será sorteada de novo depois que os candidatos do OSM entrarem (decisão do Maestro), porque `tem_candidato` é estrato.

## Etapas e tempos
| Etapa | Tempo | Resultado |
|---|---|---|
| Migrações + `db/pendentes` (0105, 0203) | ~1 s | aplicadas sem erro (primeiro teste real das duas) |
| Receita 2026-11 | 5.710 s na execução final; 23:12→03:13 no total, com duas paradas | 121.313 estabelecimentos em São Carlos, 48.251 ativos; 3,8 GB trafegados; 1.925.078 observações |
| F1-08 geo (CNEFE) | 71 s | ativos: número exato 30.045; logradouro+CEP 8.444; CEP 8.375; não localizado 1.387 |
| F1-09 classificação (com `industria`) | 243 s | 121.313; relevância alta 6.354, média 12.643; indústria 8.062 |
| F1-10 território | 464 s | ponto em setor 46.864; não localizado 1.387; bairro oficial: nenhum (IBGE não tem bairros para São Carlos) |
| F1-12 Wikidata | 404 s | 1.336 casamentos (18 por CNPJ, 1.306 por raiz, 12 desatualizados) em 54 estabelecimentos |
| Amostra (F2-04) | 109 s | população 46.551; 300 + 100; 33 segmentos; 82 estratos |
| Piloto em modo seco (F2-05) | 33 s | 260 sem candidato; 40 com candidato; 0 oportunidades; 0 falhas; ~0,1 s por estabelecimento |

## Candidatos a site
| | Elegíveis (46.551) | Amostra (300) |
|---|---|---|
| domínio de e-mail próprio | 2.850 (6,1%) | 39 |
| Wikidata | 19 | 1 |
| os dois | 14 | 0 |
| algum candidato | 2.855 (6,1%) | 40 (13%) |
| nenhum | 43.696 (93,9%) | 260 |
| domínio compartilhado (não conta) | 2.887 | 13 |
| OSM | não rodou | não rodou |

Sobre todos os ativos (48.251), domínio de e-mail próprio: **3.035 (6,3%)**. Os 4.397 (~9%) contam também os inativos.
Estratos da amostra (relevância × com candidato): alta 36 sem / 12 com; média 74 / 16; baixa 150 / 12. A amostra tem mais "com candidato" (13%) que a população (6,1%) pelo mínimo de 1 por estrato; os pesos do CSV corrigem.

## O que quebrou
1. A réplica do recorte de 2026-11 do disco não servia (cnpj-v1, sem domínio de e-mail): reimportação autorizada.
2. A carga caiu duas vezes por falha de transporte na Receita (sem 429/403/503); retomou do cache.
3. **Casamento da Wikidata não terminava com dado real** (varria 121 mil estabelecimentos por registro). Indexei por raiz e por nome; 12 testes passam; resultado igual. `ics/wikidata_sites.py` **aguarda commit**.
4. `ics.osm_sites` só aceita `--env dev`: ciclo sem OSM.
5. **Casamento por raiz espalha sites de instituição:** 13 estabelecimentos da raiz da USP receberam 56–57 sites cada (60 domínios). O verificador visitaria todos. Nenhum está na amostra (o único candidato Wikidata dela tem 1 site). Corrigir antes da amostra definitiva.
6. Disco C: foi de 20 para 13 GB livres: `pagefile.sys` do Windows está em 25 GB; bancos DEV+LAB 4,1 GB (LAB 2,0 GB).
7. **`ics.geo.cnefe --env lab` sobrescreveu `docs/reviews/F1-08-geolocalizacao.md`** (o relatório do DEV, commitado). Restaurei a versão do repo; a saída do LAB está em `C:\ics\run\piloto\provisoria\F1-08-geolocalizacao-lab.md`. O caminho do relatório deveria depender do ambiente.

## Para as 20 primeiras
As 20 primeiras linhas de `amostra.csv` estão em ordem de estrato: só **5 têm candidato**, em 5 segmentos do começo do alfabeto. `--limite 20` verificaria 5 sites. Proposta: verificar 20 estabelecimentos **com candidato**, sorteados entre os 40 da amostra (muda o texto da emenda 3: decisão do Maestro/operador).

## Arquivos
- Amostra provisória: `C:\ics\run\piloto\provisoria\amostra.csv`; gabarito provisório: `...\provisoria\gabarito_entrada.csv`. `C:\ics\run\gabarito\entrada.csv` não foi criado, para o operador não rotular um conjunto que vai mudar.
- Modo seco: `C:\ics\run\piloto\resultado.csv` e `resumo.json`.

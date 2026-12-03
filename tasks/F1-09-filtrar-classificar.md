# F1-09 — Filtrar e classificar estabelecimentos (dono: Gerente Claude; executores: Bucha Antigravity 3 = regras, Bucha Codex T1 = código, T2 = testes)
Brief §5 itens 2–4 e §8. **Regras determinísticas**, sem IA na execução.
## Proteção de dados (obrigatória para buchas Antigravity)
Buchas Antigravity **não** consultam bancos (`ics_dev`/`ics_lab`/`ics_ops`) e **não** leem `C:\ics\evidence`, `C:\ics\state` ou `C:\ics\data`. Trabalham só com dados públicos de referência (tabela CNAE do IBGE, natureza jurídica) e fixtures inventados. A execução real é do gerente; ao Maestro vão só agregados.
## Entregáveis
1. `config/segmentos.toml` (Antigravity 3): mapa **subclasse CNAE 2.3 → segmento**. Pelo menos os segmentos do §8: restaurantes, supermercados, padarias, barbearias, salões de beleza, clínicas, consultórios, farmácias, academias. Inclua outros comuns em São Carlos e `outros`. Cada linha com código, descrição oficial e fonte (link IBGE/CONCLA + data de acesso). Ambiguidades (ex.: lanchonete × restaurante, clínica × consultório) ficam numa seção `[duvidas]`, decididas pelo gerente.
2. `ics/classify.py` (T1) + testes (T2): para cada estabelecimento no estado atual (`estado_em`), deriva:
   - `segmento`: CNAE principal; os secundários servem só de desempate documentado;
   - `relevancia_comercial`: `alta` / `media` / `baixa` / `nao_aplicavel`, por regra explícita sobre segmento, situação cadastral, natureza jurídica (holding, condomínio, associação, órgão público → `nao_aplicavel`) e endereço;
   - `tipo_operacao`: `fisico_provavel` / `digital_provavel` / `sem_operacao_verificavel` / `nao_verificado`. Indícios: CNAE de comércio eletrônico, endereço residencial/sala comercial, MEI no endereço do titular. **Nunca** `confirmado`: isso exige evidência do piloto.
   Gravar como observações (fonte `classificador_v1`, ADR-009) com a versão da regra. Reclassificar = idempotente; mudar a regra = nova versão, sem apagar a anterior.
3. Execução real (gerente, só DEV, depois do B4 publicar pelo menos um mês, sem lock longo): contagem por segmento × relevância × tipo, e 20 exemplos por segmento com CNPJ mascarado para conferência.
`--basetemp` próprio; sem rede nos testes; sem commit (o Maestro revisa e commita).

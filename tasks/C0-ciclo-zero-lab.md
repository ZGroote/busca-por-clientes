# C0 — Ciclo 0 do piloto no LAB com os dados atuais (dono e executor: Gerente Claude)
Objetivo: não esperar o B4 (cerca de 24 h). O piloto só precisa do **estado atual**, não do histórico. Roda a trilha inteira uma vez, ponta a ponta, num banco descartável, para achar os problemas da integração agora.
1. **LAB** (UTF8, 5434): `migrate -Env lab`, incluindo `db/pendentes` (0105, 0203). Isso também é o primeiro teste real dessas migrações.
2. **Dados atuais no LAB:** traga o estado atual da cidade sem competir com o B4 pela Receita. Preferência: o recorte do mês mais recente que já está em disco, com `--from-recorte`. Se ele não existir, copie do DEV o estado atual (`estado_em(hoje)`) por COPY; DEV é WIN1252 e LAB é UTF8, então confira os acentos depois de carregar. Reimportar da Receita só com meu OK.
3. Rodar **F1-08** (geo), **F1-09** (classificação) e **F1-10** (território) no LAB.
4. **Wikidata (F1-12):** revisar a entrega do Pesquisador Codex, rodar a consulta real (só a fonte `wikidata`, já habilitada) e carregar no LAB.
5. **Amostra (F2-04):** sortear os 300 e a subamostra de 100 no LAB e reportar o tamanho dos estratos, quantos têm candidato a site (domínio de e-mail + Wikidata; o OSM entra quando o PBF chegar) e quantos ficam sem candidato. **Não rode o verificador**: ele precisa da minha liberação da fonte.
6. Medir o tempo de cada etapa. Entrega em `docs/reviews/C0-ciclo-zero.md`: o que quebrou, tempos, contagens e o CSV do gabarito em `C:\ics\run\gabarito\entrada.csv`.
O LAB é descartável: pode recriar à vontade. Nada vai para OPS.

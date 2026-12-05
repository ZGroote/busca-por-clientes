# Revisão K-07b: o piloto aguarda e retoma

Gerente Claude, 2026-12-04. **Devolvida (1 defeito grave, 1 ajuste).** Espera por 429/Retry-After/`FetchDeferred`, checkpoint antes da espera, limite de tentativas e conta de cota: aceitos pela leitura do diff e dos testes.

1. **A repetição refaz a verificação de titularidade e gasta o orçamento de novo.** Com 429 no inventário, a segunda tentativa recomeça do zero. Sondagem minha com `max_pages=2` na verificação: o site que teria titularidade confirmada termina `nao_verificado`/`orcamento`, sem empreendimentos nem canais, e **não é mais refeito**. Com 3 ou 8 passa. Com o limite real (5) isso ocorre em sites que usam 3 ou mais páginas na verificação. Os testes usam 8.
   Exigência (regra 15b, "sem refazer o que já passou"): checkpoint **por etapa**; titularidade concluída é guardada (referências de evidência) e a retomada vai direto ao inventário. Empreendimentos já obtidos numa tentativa não são perdidos pela seguinte (unir por URL), mesmo que ela esbarre no orçamento. Testar com os limites reais (5 e 12) e um site que use 4 ou 5 páginas na verificação.
2. **Falhas deixaram de ser refeitas** (antes, falha de armazenamento era retentada). Foi o meu "só ela" na tarefa. Manter o padrão atual e acrescentar `--refazer-falhas` explícito; o HTML que não foi guardado exige nova visita, dentro do orçamento.

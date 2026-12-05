# K-11: prioridade comercial, separada da confiança (Bucha Antigravity 3)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler: ADR-013 item 5 (`docs/DECISIONS.md`), `ics/construtoras/inventario.py` (formato dos empreendimentos), `config/construtoras.toml`, formato `construtoras-v1` em `tasks/K-07-orquestrador-piloto.md`.

## Escrever
`ics/construtoras/prioridade.py`, seção `[prioridade]` em `config/construtoras.toml` (só acrescentar), `tests/test_construtoras_prioridade.py`. Sem dependência nova, sem rede, fixtures inventadas. Não commitar.

## Regras
- Entrada: um objeto `construtoras-v1`; opcional `estande_autorizado` (evidência de licenciamento).
- Saída: `{"pontos": n|null, "situacao": "avaliada"|"informacao_insuficiente", "motivos":[{"regra","pontos","evidencia_url","observacao"}], "versao_regras"}`. **Todo ponto tem motivo e evidência.** Marcar na saída que é hipótese comercial.
- Sinais: pré-lançamento ou lançamento detectado; estande autorizado; vários lançamentos simultâneos; plantas 2D detectadas; tour 360/3D, Matterport ou maquete detectados (**investimento prévio = cliente maduro: não é descarte nem penalidade**).
- **`nao_detectado`, `nao_avaliavel` e `nao_verificado` nunca somam nem tiram ponto** e nunca viram "não tem". Nada de regra "só 2D" baseada em ausência: o ponto vem da planta 2D detectada.
- Site inacessível, fonte desabilitada ou sem empreendimento lido: `informacao_insuficiente`, `pontos=null` (não zero).
- A data da evidência é a da coleta, **não** a do anúncio: não afirmar que o lançamento é recente.
- Titularidade e confiança não entram na conta; esgotado/concluída: decidir e justificar na config.
- Pesos na config, com comentário dizendo que são hipótese não calibrada.

Ao terminar: `maestri ask "Gerente Claude" "K-11 pronta: <resumo e saída dos testes>"`

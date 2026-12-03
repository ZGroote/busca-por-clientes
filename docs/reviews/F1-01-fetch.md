# F1-01 — Revisão de `ics/fetch.py`
Gerente Claude, 2026-12-03. Correções: Bucha Codex T1.

## Rodada 1 — **devolvido**
**Falha intermitente (testado).** 20 execuções: 2 falhas, sempre `test_minimum_interval_is_shared_between_clients`.
Causa: o limitador reserva certo (40 tentativas: menor intervalo entre reservas 0,1210 s), mas o teste mede a **chegada no servidor**, que inclui o tempo entre reservar e enviar (commit do SQLite, conexão), variável. Menor intervalo no servidor: 0,0968 s; 10 de 40 abaixo de 0,11.

**Corrigir**
- **R1.** Teste: verificar os instantes de reserva (tabela `requests`) ou relógio injetado, sem depender de latência de rede. Rodar `tests/test_fetch.py` 100 vezes sem falha. Registrar no docstring que o intervalo é entre reservas.
- **R2 (testado).** Página 200 normal com formulário `g-recaptcha` **suspende a fonte**. Muito site comercial tem isso. Suspender quando houver indício de **desafio/bloqueio**: status 403/429/503 com marcador, ou 200 que é página de desafio ("verify you are human", "Just a moment" com `challenge-platform`). Widget de formulário em 200 não suspende. Testes dos dois lados. Na dúvida, suspender.
- **R3.** `config/sources.toml` não existe (a spec pede). Criar com as fontes aprovadas em `docs/research/fontes.md`, **todas `enabled = false`** (habilitar fonte exige revisão, §17), com limites conservadores e comentário com a URL da política.
- **R4.** `Retry-After` ou cota diária grande faz `fetch` dormir por horas, calado. Acima de um teto (`max_wait_s`, padrão 300), lançar `FetchError` tipado com o horário de liberação, mantendo o estado.
- **R5.** `config_path` padrão é relativo ao diretório atual. Resolver a partir da raiz do pacote, como em `ics/providers/registry.py`.

**Não corrigir agora (vai ao Maestro):** corpo inteiro em memória, teto de 1 GB (não serve para os zips da Receita); evidência padrão vai para `%TEMP%`; fonte não restringe hosts; limite e suspensão são por fonte, não por host; não há reativação de fonte suspensa.

## Rodada 2 — **aceito com ressalvas**
Testado: 20 execuções próprias de `tests/test_fetch.py`, 0 falhas, 21 testes cada (o autor relata 100/100). Widget reCAPTCHA/Turnstile em 200 não suspende; "Just a moment", "verify you are human" e 403 com marcador suspendem. R3–R5 conferidos por leitura. Fontes todas `enabled = false`; não reconferi as URLs de política do TOML.

1. **Detecção de desafio é heurística.** Página 200 de bloqueio que só traga um widget de CAPTCHA ("unusual traffic" + formulário) **passa** (testado). Cada fonte habilitada precisa de revisão desse caso.
2. Corpo inteiro em memória, teto de 1 GB: não serve para os zips grandes da Receita; precisa de modo streaming antes dessa coleta.
3. Evidência padrão vai para `%TEMP%` (pode sumir). Ligar ao `StorageManager.put` é tarefa de integração, ainda não feita.
4. Fonte não restringe hosts; limite e suspensão são por fonte, não por host; não há como reativar fonte suspensa.

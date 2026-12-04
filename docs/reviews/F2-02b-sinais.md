# F2-02b — Revisão (Gerente Claude, 2026-12-04)

**Aceita, com duas correções minhas** em `ics/site_verifier.py`:
- sinais `campo_form`/`campo_input`/`pagina_form` casavam em qualquer texto da página (a palavra "file" num parágrafo marcava orçamento on-line); agora só dentro de formulário/campo, com teste;
- acentos corrompidos em 3 mensagens de erro.
157 testes passaram antes das correções (verificador, oportunidades, tecnologias, fetch); depois, 43 do verificador.

**Limites para o Maestro decidir antes do piloto:**
1. `max_pages = 3` (página inicial + 2) e a leitura só é "completa" se não sobrar nenhum link prioritário. Um site comum, com contato, sobre, privacidade e serviços, fica incompleto → o motor não gera oportunidade. Além disso, `servicos`/`produtos` são as últimas da fila, justamente onde estão catálogo, tour e cardápio.
2. Site montado por JavaScript entrega HTML quase vazio: as funcionalidades parecem ausentes. Não há detecção disso.
3. Quem chama `verify_site` precisa passar o segmento; sem ele nenhuma funcionalidade é procurada.
4. Sinais não testados em sites reais.

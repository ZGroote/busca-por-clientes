# F2-02e — Revisão (Gerente Claude, 2026-12-04)

**Aceita com 2 correções feitas pelo gerente.** (1) um segundo CNPJ de outra raiz junto do CNPJ do estabelecimento saía `conflitante`; agora é `provável`, e `conflitante` só sem nenhum CNPJ da própria raiz. (2) palavras genéricas de ramo (`palavras_de_ramo` em `config/nome_distintivo.toml`) além do nome do segmento. 112 testes passam.

## Efeitos a conhecer
- Página dependente de JavaScript não falha mais a verificação: o site conta como alcançado, com cobertura limitada e funcionalidades `nao_avaliavel`.
- Observações antigas (`completa: true`) não geram mais oportunidade: falta o campo de cobertura.
- O número depois de vírgula também captura outros números; só vale junto de razão social e logradouro.
- Critérios congelados: medir na amostra definitiva, excluindo as 20 (`amostra.py --excluir`).

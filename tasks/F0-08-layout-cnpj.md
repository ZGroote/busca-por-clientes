# F0-08 — Conferir layout oficial do CNPJ (executor: Bucha Antigravity · revisor: Gerente Claude)
Bloqueia o parser. Ache o PDF/documento OFICIAL de layout dos dados abertos do CNPJ (Receita, versão vigente incluindo CNPJ alfanumérico desde 31/07/2026). Baixe só o documento (pequeno).
Entregue em docs/research/cnpj-layout.md: URL exata + data + sha256 do arquivo; para Estabelecimentos, Empresas, Simples, Municípios, CNAEs: ordem das colunas, nome, tipo, tamanho, separador, encoding, aspas, formato de data. Confira contra 5 linhas reais lidas em streaming do primeiro zip de Estabelecimentos (pare de ler após 5 linhas; não salve o zip).
Marque cada coluna como `conferido` (PDF + amostra batem) ou `divergente`.
Ao terminar: maestri ask "Gerente Claude" "F0-08 pronto: <resumo>"

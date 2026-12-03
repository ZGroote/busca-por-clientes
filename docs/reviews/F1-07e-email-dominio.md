# F1-07e — Revisão: domínio do e-mail cadastral (ADR-008 emenda 1)
Gerente Claude, 2026-12-03. Executores: Codex T1 (código, ~354 s), Codex T2 (testes, 13:36); tokens indisponíveis.

## Veredito: aceita
- Código lido linha a linha: a parte local é cortada na sanitização, antes de qualquer gravação; telefones e fax seguem apagados; recorte antigo (`""`) não gera fato; sem a lista, a carga falha; `EXTRACTOR = cnpj-v4`.
- T2: importador 46/46; suíte 260 passed, 1 skipped, 1 failed (teste de exportação da F1-10, desatualizado pela emenda).
- Quebra proposital (minha): 11/11 pegas, controle sem mudança passa (parte local gravada, sem lista, sem subdomínio, dígitos longos, telefones mantidos, recorte antigo com fato, estado confirmado, descartado como não informado, releitura não idempotente, lista vazia, versão antiga).
- Junto entra `app_connection` com `client_encoding=UTF8` (ver F1-09).

## Ressalvas
1. O originais arquivados (cifrados no Drive) continuam contendo o e-mail completo, como o resto do arquivo da Receita.
2. Domínio de escritório de contabilidade ou outro terceiro é ruído esperado: pista `provavel`, medir no piloto.
3. 2023-05 (publicado em v3) não tem `dominio_email`; recarga por `--from-recorte` dele não cria o fato.

## Implantação no B4
**Suspensa** (mesmo dia): a ADR-008 ganhou 5 salvaguardas (commit db350ca; `tasks/F1-07e-emenda1.md`) que este veredito não cobre. O B4 segue no `cnpj-v3`; a cópia `b4-v4` preparada foi apagada sem ter rodado. O `cnpj-v4` só entra após aceite da emenda, em fronteira de mês.

## Emenda 1 (salvaguardas): aceita
- T1 (4:46) e T2 (12:05), tokens indisponíveis. Importador sem defeito reproduzido; suíte 275 passed, 1 skipped, 1 failed (`test_fetch` não espera a fonte `ibge_geo`, habilitada na F1-10).
- Diff lido: redação ocorre depois dos downloads e antes de arquivar os recortes.
- Quebra proposital: **13/13 pegas**, controle passa (natural mantido, empresa ausente, limite 3, nunca compartilha, filial contando, sem PSL, exceção, curinga, punycode, checkpoint, hash do recorte, replay, estado do compartilhado).
- SSRF: não há verificador; é porta obrigatória (teste exigido) quando ele nascer.
- Ressalvas: contagem de "compartilhado" é por mês e dentro do recorte de São Carlos; se um mês falhar no meio, recortes locais ainda não redigidos ficam em `C:\ics\state` até a retomada.
- `config/public_suffix_list.dat`: publicsuffix.org, MPL-2.0, versão 2026-12-03_12-11-11 UTC, sha256 `009b981ceba12318…`.
- Entrada no B4: cópia `C:\ics\run\b4-v4` após a publicação de 2023-07.

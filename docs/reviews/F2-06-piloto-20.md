# Piloto, etapa 1: 20 com candidato (Gerente Claude, 2026-12-04)

LAB, semente 204300100, 17 segmentos. Fonte `site_estabelecimento` ligada só durante a execução e de volta a `enabled=false`. Dados por empresa ficam fora do repo: `C:\ics\run\piloto\resultado_20.csv`, `resumo_20.json` e `revisao_20.md`.

## Resultado
| | |
|---|---|
| site alcançado (disponibilidade confirmada) | 11 |
| domínio não existe no DNS | 7 (gravados como `robots_indisponivel`, defeito corrigido depois) |
| `robots.txt` indisponível com domínio que resolve | 1 (causa não verificada) |
| exige JavaScript | 1 |
| titularidade confirmada (CNPJ do estabelecimento no site) | 1 |
| associação provável | 1 |
| oportunidades | 0 |
| requisições / tempo somado | 117 / 1.816 s (um site levou 687 s) |

## O que a revisão mostra
1. **Domínio de e-mail é candidato fraco.** Dos 20, 7 domínios não existem; entre os alcançados há site que, pelo título, é de contabilidade de outra cidade, de escola de outra cidade e de grandes redes. A titularidade `não verificado` está certa nesses casos. "Disponibilidade confirmada" não quer dizer "site da empresa".
2. **Titularidade quase nunca fecha:** 1 em 11. Na maioria o site não mostra CNPJ nas páginas lidas; nenhum caso fechou como `provável` por nome+CEP+número. Não verifiquei se isso é do site ou do extrator: pede conferência humana.
3. **Zero oportunidades:** 12 dos 20 segmentos não têm protocolo (197 dos 300 da amostra); nos demais, a titularidade não fechou ou a leitura ficou incompleta.
4. **"Leitura completa" com 1 página** acontece quando o site não expõe links prioritários (comum em site montado por JavaScript): risco de afirmar ausência de funcionalidade que existe.
5. **Os 280 restantes têm só 20 a verificar** (a amostra tem 40 com candidato).

## Defeitos achados e corrigidos nesta etapa
Segmento sem protocolo derrubava a verificação; link `mailto:`/`tel:` derrubava o site; DNS inexistente rotulado como `robots_indisponivel`. As observações já gravadas no LAB mantêm o rótulo antigo.

## Em aberto (decisão do Maestro)
`robots.txt` com resposta 404 é tratado como indisponível (não visita o site). A RFC 9309 (§2.3.1.3) permite acesso quando o arquivo responde 4xx. É regra de coleta; não mudei.

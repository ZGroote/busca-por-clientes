# F2-03 — Página de rotulagem do padrão-ouro (executor: Pesquisador Codex, depois da F1-12; dono: Gerente Claude)
ADR-011: o operador rotula 100 estabelecimentos às cegas. Esta tarefa entrega a **ferramenta**, sem dados reais.
## Entrega
`scripts/piloto/gabarito.py`: lê um CSV (`id, nome_fantasia, razao_social, logradouro, numero, bairro, cep, segmento`) e gera **um único HTML offline** (`C:\ics\run\gabarito\gabarito.html`, fora do repo) com:
- uma linha por estabelecimento, mostrando só os campos acima (nenhum resultado automático do sistema);
- links prontos que abrem em nova aba: Google (`nome + "São Carlos"`), Google Maps, Instagram (busca pelo nome via Google com `site:instagram.com`);
- campos: site, Instagram, Google Business, cada um com "não encontrado"; observação livre; tempo gasto (cronômetro automático por linha);
- salvamento automático no `localStorage` e um botão "exportar CSV"; retomar de onde parou; progresso "37/100".
- HTML/CSS/JS puros, sem bibliotecas nem CDN, funcionando ao abrir o arquivo direto.
`tests/test_gabarito.py`: gera o HTML a partir de um CSV inventado de 3 linhas e confere os links (codificados corretamente), que o HTML não contém nada além das colunas permitidas e que acentos e aspas não quebram a página.
Sem dados reais, sem rede, sem commit.

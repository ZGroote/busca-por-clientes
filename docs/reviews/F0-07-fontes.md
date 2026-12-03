# F0-07 — Revisão de F0-02 e F0-03
Gerente Claude. Acessos em 2026-12-03. Revisão por amostra.

## Rodada 1 — veredito: **devolvido para correção**

### Conferido por mim
| Item | Resultado |
|---|---|
| TOM 7079 = São Carlos-SP | **Confirmado.** https://www.gov.br/receitafederal/dados/municipios.csv traz `7079;3548906;SÃO CARLOS;São Carlos;SP` e `8315;4216008;...;SC` (testado, HTTP 200). |
| `Municipios.zip` | 43.443 bytes, SHA-256 `694b8fa71b0b4d1fc06299effd7f559836881139ef55d57e120f428218a60c2c`; tem 7079, 7867 e 8315 (testado). **Não tem UF.** |
| WebDAV `.../public.php/dav/files/YggdBLfdninEJX9/` | Responde (testado). `2026-11/`: 37 zips, 7.870.490.248 bytes (confere). URL legada: 404 (confere). |
| Nominatim | https://operations.osmfoundation.org/policies/nominatim/ (testado). |
| Overpass | https://dev.overpass-api.de/overpass-doc/en/preface/commons.html (testado): "about 10000 requests per day ... below about 1 GB per day". |
| CNEFE | https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/ (lido por subagente): coordenadas por endereço; `Coordenadas_enderecos/Municipio/35_SP/3548906.zip`, 740K. |

### Correções exigidas — `cnpj-receita.md`
- **C1.** §1 diz que `PROPFIND` retornou `200 OK`; o retorno é `207 Multi-Status`. Saída declarada como testada não confere. Refazer o teste e colar a saída real; revisar os demais "testado".
- **C2.** §4: a tabela citada não tem UF e não prova qual código é de SP. Citar a tabela TOM×IBGE acima.
- **C3.** §5: estimativa de volume cita só as páginas iniciais de portaldacidade.com (403 no meu acesso) e sebrae.com.br, que não sustentam os números. Dar a URL exata com o trecho ou marcar `não verificado` e apagar os números, inclusive "~86%", "2x a 3x" e "40k–130k".
- **C4.** §2: somas erradas. Estabelecimentos1–9 = 3.139.779.107; Empresas1–9 = 815.441.636.
- **C5.** §3: layout sem link. Colocar a URL exata do documento, ou marcar `não verificado`.
- **C6.** §1: CC BY-**ND** significa "sem derivações", o oposto do que o texto conclui. A licença é a do rodapé do site, não a do conjunto. Registrar licença do conjunto como `não verificado` (ou achá-la) e conferir o art. 4º do Decreto 8.777/2016 com citação literal.
- **C7.** §6: `NATUREZA_JURIDICA 2135` é empresário individual, não identifica MEI sozinho; MEI vem de `Simples`.

### Correções exigidas — `fontes.md`
- **F1.** Faltam as colunas do §6 do brief: **frequência de atualização, confiabilidade (com critério), permissão de armazenamento, estado operacional**. Sem evidência: `não verificado`.
- **F2.** Nominatim: o texto não "proíbe explicitamente" todo bulk. Diz que é "not encouraged"; pequenos lotes únicos "may be permissible" com 1 thread e 1 máquina; execuções com mais de 1 dia ou periódicas ficam em 4 req/min; "Systematic queries" são proibidas. Citar literalmente e dar veredito para o nosso caso (dezenas de milhares de endereços, recorrente).
- **F3.** Georreferenciamento: **CNEFE/IBGE 2022 ficou de fora** como fonte. Linha própria, com arquivos de São Carlos, tamanho, colunas do dicionário (latitude, longitude, `NV_GEO_COORD`), data, licença e como casar com o endereço do CNPJ. Não baixar arquivos além do dicionário e do município.
- **F4.** Overpass: o limite citado é de outra página (acima). A wiki também diz que o servidor principal é "for use by the OSM community only"; avaliar o veredito com essa frase.
- **F5.** Prefeitura: verificar o Portal da Transparência (link em http://www.saocarlos.sp.gov.br/index.php/acesso-a-informacao.html) e procurar lista de alvarás ou inscrições antes do veredito. Navegação manual de poucas páginas; CAPTCHA ou bloqueio → parar. Se nada achar: `não localizado`, com as páginas visitadas.
- **F6.** iFood e lojas de apps: "termos proíbem" sem link do termo e sem trecho. Citar ou marcar `não verificado`. Veredito `não usar` pode ficar.
- **F7.** "lido" sempre com link da página específica, não da home.

## Rodada 2 — C1–C7 e F1–F7 conferidos por amostra; ainda **devolvido**
Conferido (testado): CNEFE `3548906.zip` (757.870 bytes) e `3548906_SAO_CARLOS.zip` (3.169.010 bytes), 143.200 linhas cada, colunas como descritas; no completo, CEP e logradouro preenchidos em todas, número em 135.895; `NV_GEO_COORD` 1 = 121.792, 2 = 21.237, 3–5 = 171. Citação da wiki do Overpass confere. Portal da prefeitura responde 200 (redireciona para scarlos.sisvetor.com.br); na página de entrada não achei menção a alvará, inscrição ou dados abertos.

- **R1 (`fontes.md`, Overpass).** "This server is for use by the OSM community only" exclui este projeto. Veredito do servidor público: `não usar`. Registrar o extrato OSM (ex.: Geofabrik) como linha própria, com termos, tamanho e frequência, ou `não verificado`.
- **R2 (`fontes.md`).** "Estado operacional: Ativo" sem teste (Google, Instagram, Facebook, LinkedIn, iFood, lojas) → `não verificado`.
- **R3 (`fontes.md`).** A seção "Resumo Estratégico" sumiu na correção. Restaurar, atualizada.
- **R4 (`cnpj-receita.md`).** Falta o CNPJ alfanumérico, emitido desde 31/07/2026: https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf . Os campos de CNPJ descritos como "dígitos" precisam ser texto que aceita letras. Abrir a fonte antes de afirmar o formato.
- **R5 (`cnpj-receita.md`).** Decreto 8.777 art. 4º "conferido via busca em fontes jurídicas" sem URL: dar a URL de onde o texto foi lido ou marcar `não verificado`.

## Veredito final: **aceito com ressalvas**
R1–R5 conferidos. Geofabrik: `HEAD` com redirecionamento → 200, 864.787.568 bytes, 2026-12-02 (testado).

**CNPJ alfanumérico, lido por mim** no PDF oficial (GET respondeu 200; o bucha recebeu 403 em `HEAD`): https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf
- 14 posições; as 12 primeiras aceitam 0–9 e A–Z; DV numérico, módulo 11 sobre o código ASCII dos caracteres.
- Ordem `0001` indica matriz só na geração. Usar o campo matriz/filial, nunca o sufixo.

**Ressalvas**
1. Layout das colunas não conferido no PDF oficial. **Bloqueia o parser.**
2. Licença do conjunto CNPJ e texto do art. 4º do Decreto 8.777: não verificados.
3. Taxa de casamento CNPJ↔CNEFE não medida; 7.305 dos 143.200 endereços sem número.
4. Termos do servidor Geofabrik não verificados.
5. Do §6 do brief seguem sem pesquisa: diretórios comerciais, sites institucionais, plataformas de agendamento e delivery além do iFood, buscadores.
6. Prefeitura: `não localizado` vale só para as duas páginas visitadas, não para o portal inteiro.
7. Volume de CNPJs em São Carlos: não verificado; sai da primeira importação.

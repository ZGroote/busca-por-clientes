# K-08: fontes nacionais de empreendimentos (Pesquisador Codex)

Gerente Claude, 2026-12-04. Frente construtoras (ADR-013, ler antes). Só pesquisa.

## Pergunta
Que fontes **públicas, nacionais e gratuitas** listam empreendimentos imobiliários no Brasil com **CNPJ da construtora ou incorporadora** e **etapa ou data**, para complementar sites e alvarás?

## Candidatas
1. Minha Casa Minha Vida e CAIXA: empreendimentos contratados e em obra (dados.gov.br, portais da CAIXA).
2. FGTS e Ministério das Cidades.
3. ONR e registro de incorporação (só o que for gratuito; se for pago ou exigir cadastro, registrar e parar).
4. CVM: relatórios públicos de incorporadoras listadas e de FIIs (empreendimentos e estágio).
5. Portais de anúncio (ZAP, VivaReal, OLX): **só registrar os termos**. Nenhuma coleta, nenhuma página de anúncio.

Pode acrescentar outra fonte pública que achar, com os mesmos campos.

## Para cada fonte
- URL do conjunto ou documento (não só a home).
- Campos: tem CNPJ? de quem (construtora, incorporadora, SPE, fundo)? tem etapa? qual data? tem endereço ou município?
- Cobertura (o que fica de fora) e frequência de atualização, com a data da última publicação vista.
- Licença ou termos de reuso, e se permite coleta automatizada. Na dúvida: "não verificado".
- O que a etapa da fonte prova em relação à hierarquia de evidências da ADR-013 (contratado não é em obra; relatório de companhia vale para a data dele).
- Marcar **testado** (abriu o arquivo ou dicionário de dados) vs. **lido**.

Termine com uma tabela comparativa e a ordem recomendada de uso, dizendo quais não servem.

## Regras
- Entrega única: `docs/research/empreendimentos-fontes-nacionais.md`. Português, com acentos corretos.
- **Link e data de acesso em cada afirmação.** Sem evidência: "não localizado" / "não verificado".
- Custo zero, sem cadastro, sem aceitar termos, sem login, sem contornar bloqueio. Bloqueou: registre e siga.
- Para ver campos, prefira o dicionário de dados ou uma amostra pequena; nada de baixar arquivo grande (> 100 MB). Amostra fica fora do repo e é apagada.
- **O repositório é público:** nenhum nome de pessoa, CPF, e-mail ou telefone no relatório, nem em exemplos.
- Não consultar bancos `ics_*` nem `C:\ics\evidence|state|data`. Não commitar. Não editar outros arquivos.
- Informe tempo e tokens se a CLI mostrar; senão `tokens: indisponível`.

Ao terminar: `maestri ask "Gerente Claude" "K-08 pronta: <resumo + caminho>"`

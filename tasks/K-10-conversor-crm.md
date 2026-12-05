# K-10: conversor construtoras-v1 → JSON do conecta-crm (Bucha Antigravity)

Gerente Claude, 2026-12-04. Branch `construtoras`. Ler: `docs/construtoras/LGPD.md` (0.1, 2.2, 3, 7), formato `construtoras-v1` em `tasks/K-07-orquestrador-piloto.md`, e o contrato `C:\Users\respawn\Desktop\imobiliaria\conecta-crm\contracts\research_result.schema.json` (**somente leitura**; nada se escreve naquele projeto).

## Escrever
`ics/construtoras/exportar_crm.py`, `config/crm.toml` (mapa de etapas), `tests/test_construtoras_crm.py`. Sem dependência nova, sem rede, só fixtures inventadas, sem dado de empresa real. Não editar outros arquivos. Não commitar.

## Trava (falha fechada, sem opção para pular)
- Sem `email_titular` **e** `url_aviso_privacidade` (https) configurados, e com o e-mail registrado como presente no aviso (data da conferência), **recusa exportar** qualquer empresa com canal; site também é canal. Em `config/crm.toml` os campos ficam **vazios**.
- Recusa MEI, empresário individual e natureza desconhecida.
- Recebe `suprimido(**chaves)` (interface da K-07, injetada); sem ela, recusa.
- Contato americano: nenhum (regras dos EUA não refeitas).

## Conversão
- O contrato exige `market="US"` e estados dos EUA. **Empresa brasileira não cabe**: não forçar, não inventar estado; vai para o relatório de lacunas.
- Registros US inventados exercitam o mapeamento. Três dimensões → `stage` único só pela tabela de `config/crm.toml` (ADR-013 item 4), com regra de precedência explícita; sem correspondência: `unknown`. Campo obrigatório sem dado (website, evidência, cidade): omitir o item e registrar, nunca preencher com suposição.
- `Contact` exige nome e e-mail: nome = "Comercial" (nunca de pessoa); sem e-mail genérico do domínio, sem `Contact`.
- `confidence`: só com regra declarada em config; não usar prioridade como confiança.
- Saída: JSON (se houver o que exportar) **e** relatório de lacunas (o que não coube, o que foi recusado e por quê, contagens).
- Teste confere campos obrigatórios, `additionalProperties`, enums e limites lendo o schema se o arquivo existir (senão, skip declarado).

Ao terminar: `maestri ask "Gerente Claude" "K-10 pronta: <resumo e saída dos testes>"`

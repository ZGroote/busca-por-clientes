# Revisão K-10: conversor para o CRM

Gerente Claude, 2026-12-04. **Devolvida: defeito grave.**

1. **Empresa brasileira é exportada como americana** (testado: CNPJ com `uf_sede="SC"`, Santa Catarina, saiu `market="US"`, `state="SC"`). AL, MA, MS, MT, PA, SC existem nos dois países. UF nunca decide o mercado: registro com CNPJ ou `cidade_piloto` é brasileiro; só exporta registro que declare `mercado="US"` explicitamente. Testar essas seis siglas.
2. **Etapa afirma venda sem prova**: construtiva `concluida` vira `completed_active_sales` mesmo sem dado comercial. Exigir comercial `em_comercializacao` ou `lancamento`; senão `unknown`.
3. `observed_at` de projeto usa um campo que não existe (`p["data"]`) e cai na hora da exportação. Usar a data da evidência; sem evidência datada, omitir o projeto.

## Aceito
Trava de privacidade com campos vazios, supressão obrigatória, recusa de MEI e natureza desconhecida, nenhum contato americano, relatório de lacunas.
Menor: o ramo que montaria contato é inalcançável (`mercado_us=True` fixo). Pode apagar.

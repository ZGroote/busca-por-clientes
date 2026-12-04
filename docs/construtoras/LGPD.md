# Frente construtoras: legítimo interesse, aviso de privacidade e lista de supressão (K-06)

Gerente Claude, 2026-12-04. Base: ADR-013 item 7. **Rascunho técnico; não é parecer jurídico.** Recomenda-se revisão por advogado antes do primeiro contato (que é decisão e ato do operador, fora deste projeto).

## 0. Decisões do operador (2026-12-04, via Maestro)
| Item | Situação |
|---|---|
| Controlador | **definido**: a empresa Conecta Imóveis 3D, com o operador como responsável; razão social e CNPJ **a preencher** |
| E-mail do titular | **a definir** |
| Coleta de canais corporativos | **liberada** (site, telefone comercial, e-mail do domínio da empresa, formulário): a lista é para consulta do operador |
| Bloqueio | **nenhum contato antes de o aviso de privacidade estar publicado com o e-mail definido**; trava na exportação para o CRM (0.1) |
| MEI e empresário individual | **fora** da base de contato nesta fase (confirmado) |
| EUA | regras refeitas para os padrões de lá (CAN-SPAM e leis estaduais de privacidade) **antes de coletar qualquer contato americano** |
| Retenção de contato: 12 meses | mantida |
| Formato de saída | o nosso (empresa, empreendimento, 3 dimensões, evidências); conversor para o CRM fica para depois; contrato do conecta-crm é decisão do operador em outro projeto |
| Evidência do inventário | HTML guardado como no verificador: cifrado (`crypt:evidence`), 90 dias |

A liberação da coleta não habilita fonte: `site_inventario` e `site_estabelecimento` seguem desabilitadas até OK próprio.

## 0.1 Trava de exportação para o CRM
Requisito para o exportador (**ainda não implementado**; o conversor não existe):
- Só exporta contato, ou qualquer canal, se estiverem registrados **o e-mail do titular** e **a URL do aviso de privacidade publicado** contendo esse e-mail.
- Faltando um dos dois, **recusa** (falha fechada); não há opção para pular.
- A conferência de que o aviso está no ar é um ato registrado com data; o sistema não publica nada.
- Soma-se à lista de supressão (seção 3); uma não substitui a outra.
- O mesmo bloqueio vale fora do sistema: o operador não contata empresa da lista antes disso.
- Teste mínimo: sem e-mail ou sem URL do aviso, a exportação recusa.

Até a publicação, os canais coletados ficam só para consulta do operador.

## 1. O que a lei exige (lido em 2026-12-04)
Fonte: [Lei 13.709/2018 compilada](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/L13709compilado.htm).
- Art. 5º I: dado pessoal é informação de pessoa **natural** identificada ou identificável. Dado de pessoa jurídica não é, mas e-mail, telefone ou nome que identifiquem alguém dentro dela são.
- Art. 7º IX e art. 10: legítimo interesse só para finalidades legítimas, em situações concretas (art. 10 I: apoio e promoção das atividades do controlador); apenas os dados **estritamente necessários** (§1º), com **transparência** (§2º); a ANPD pode pedir relatório de impacto (§3º).
- Art. 7º §§3º, 4º, 6º e 7º: dado público ou tornado público não dispensa finalidade, boa-fé, princípios nem direitos do titular.
- Art. 9º: informação clara sobre finalidade, duração, controlador, contato, compartilhamento e direitos. Art. 16: eliminar ao fim do tratamento. Art. 18: direitos do titular. Art. 37: registro das operações, em especial no legítimo interesse. Art. 41: encarregado.
- [Guia da ANPD sobre legítimo interesse](https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia_legitimo_interesse.pdf) (v1.0, fev/2024): teste em três fases (finalidade; necessidade; balanceamento e salvaguardas); o modelo não é obrigatório. **Li só o resumo da busca, não o PDF.**
- [Resolução CD/ANPD 2/2022](https://www.gov.br/palmares/pt-br/midias/arquivos-menu-acesso-a-informacao/legislacao/resolucao-cd-anpd-n2-2022.pdf): agente de pequeno porte pode dispensar o encarregado, mantendo canal com o titular. **Não verificado** se a Conecta se enquadra; li só o resumo da busca.

## 2. Teste de legítimo interesse

### 2.1 Finalidade
Identificar **empresas** que lançam imóveis e a situação de seus empreendimentos, para o operador decidir se oferece serviço de maquete e tour 3D (Conecta Imóveis 3D). É interesse comercial legítimo, específico e atual. Não inclui: disparo automático, venda ou cessão da base, perfil de pessoas, crédito, ou qualquer decisão sobre pessoa física.

### 2.2 Necessidade
| Dado | Necessário? | Regra |
|---|---|---|
| Razão social, CNPJ, CNAE, situação, município e UF da sede | sim | dado de pessoa jurídica |
| Sócios | só **pessoa jurídica** | para ligar SPE e grupo; sócio pessoa física nunca é lido para a base |
| Empreendimento: nome, endereço da obra, etapa, documento público | sim | sem nome de proprietário pessoa física ou responsável técnico |
| Site, telefone comercial, e-mail **do domínio da empresa**, formulário | sim, um canal basta | publicados pela própria empresa, com URL e data |
| E-mail cadastral da Receita | só se for do domínio da empresa | provedor gratuito fica fora |
| Nome, cargo, perfil ou telefone de funcionário | **não** | removido antes de gravar, inclusive nos trechos de evidência |
| Empresário individual e MEI | **fora da base de contato** nesta fase | razão social é o nome da pessoa (às vezes com CPF); canais costumam ser pessoais. Contar no universo, sem contato |

Alternativas menos invasivas já adotadas: só fontes públicas e corporativas; nenhum enriquecimento comprado; nada de redes sociais de pessoas.

### 2.3 Balanceamento
- **Expectativa:** uma empresa que anuncia lançamentos e publica canal comercial espera propostas B2B ligadas à atividade. Não espera ter funcionários catalogados nem receber contato insistente.
- **Impacto sobre pessoas:** baixo com as regras acima. Resta: canal que na prática é de uma pessoa (microempresa, e-mail `nome@dominio`), e dado público desatualizado.
- **Salvaguardas:** só canais genéricos (`contato@`, `comercial@`, `vendas@`); e-mail que pareça nominal não é guardado; nenhum envio feito pelo sistema; aviso de privacidade; oposição em um passo e lista de supressão; retenção curta de contatos; acesso só do operador; evidência cifrada fora da máquina; nenhum dado sensível.

### 2.4 Conclusão (proposta)
Legítimo interesse **adequado** para a finalidade 2.1, **condicionado** às salvaguardas acima. Se alguma não puder ser cumprida, não coletar o contato. Refazer o teste: após o piloto das 3 cidades, ao mudar a finalidade ou os dados, e antes dos EUA (CAN-SPAM e leis estaduais de privacidade, **ainda não pesquisadas**): nenhum contato americano é coletado antes disso.

## 3. Lista de supressão
**Objetivo:** quem pediu para sair não volta por reimportação, nova coleta ou recriação do banco.
- **Onde:** arquivo SQLite próprio, `C:\ics\state\supressao.sqlite3`, **fora** do Postgres (que é recriado e refeito por replay), incluído no backup. Nunca no repositório.
- **Chaves:** CNPJ completo, raiz do CNPJ, domínio, e-mail e telefone normalizados, guardados como HMAC-SHA256 com segredo em `C:\ics\secrets\`. É pseudonimização, não anonimização: CNPJ é enumerável por quem tiver o segredo.
- **Registro:** chave, tipo, escopo (`contato` ou `tudo`), data do pedido, referência do pedido sem dado pessoal, data de aplicação. Só se acrescenta; remover exige pedido expresso do próprio titular.
- **Aplicação em três pontos:** (1) na importação, antes de gravar contato; (2) na coleta, antes de visitar o domínio, quando o escopo for `tudo`; (3) na **exportação** para o CRM, última barreira.
- **Falha fechada:** sem acesso à lista ou ao segredo, não há importação de contato nem exportação.
- **Exclusão:** apaga contato e trechos de evidência nas bases; substitui objetos de evidência por versão sanitizada com auditoria (como na ADR-012); nos brutos e backups, a exclusão ocorre na expiração ou por procedimento controlado, registrado, e a restauração de um backup reaplica a lista antes de qualquer uso.
- **CRM:** o operador precisa aplicar o mesmo pedido no conecta-crm (fora deste projeto). A exportação deve enviar a lista de chaves suprimidas, se o contrato permitir (hoje **não tem campo**).
- **Testes mínimos quando implementar:** reimportação não reinsere; banco recriado não reinsere; exportação filtra; sem segredo, recusa.

## 4. Retenção
| Dado | Prazo |
|---|---|
| Contatos | **12 meses** sem reconfirmação na fonte; depois apagar (aprovado) |
| HTML bruto de site | 90 dias (como na ADR-012) |
| Trechos de evidência | enquanto a afirmação valer, sem dado pessoal |
| Histórico econômico (CNPJ, empreendimento, etapa) | mantido, separado dos contatos |
| Lista de supressão | indefinido (é o que garante a exclusão) |

## 5. Aviso de privacidade (rascunho para publicar no site do controlador)
> **Como tratamos dados de empresas do setor imobiliário**
> **Quem somos:** Conecta Imóveis 3D [razão social e CNPJ a preencher]. **Contato para privacidade:** [e-mail].
> **O que fazemos:** reunimos informações públicas sobre incorporadoras, loteadoras e construtoras e seus empreendimentos para avaliar se nossos serviços de maquete e tour 3D podem ser úteis a elas.
> **Dados:** identificação da empresa, empreendimentos e etapa, e canais comerciais publicados pela própria empresa. Não coletamos dados sensíveis nem cadastramos funcionários.
> **Fontes:** cadastro CNPJ da Receita Federal, dados abertos de licenciamento e o site da empresa.
> **Base legal:** legítimo interesse (art. 7º, IX, da Lei 13.709/2018).
> **Compartilhamento:** não vendemos nem cedemos os dados; usamos serviços de armazenamento para guardá-los.
> **Prazo:** contatos por até 12 meses sem reconfirmação.
> **Seus direitos (art. 18):** confirmar e acessar, corrigir, pedir bloqueio ou eliminação, opor-se. Escreva para [e-mail]; atendemos sem custo e não voltamos a incluir quem pediu para sair. Você também pode reclamar à ANPD.

Todo primeiro contato do operador deve dizer a origem do dado, linkar o aviso e oferecer a saída.

## 6. Registro das operações (art. 37)
Manter uma ficha por operação (importação CNPJ, licenciamento, inventário de site, exportação): finalidade, dados, fonte, base legal, retenção, destino, data. A auditoria de execuções do sistema cobre a parte técnica; a ficha ainda **não existe**.

## 7. Pontos que afetam o contrato do CRM (lido, não editado)
`contracts/research_result.schema.json`:
- `Contact` **exige** `name` e `email`. Proposta: `name` = nome da empresa ou do setor ("Comercial"), nunca de pessoa; sem e-mail corporativo genérico, não enviar `Contact`.
- Não há campo para origem do dado, base legal, supressão ou canal que não seja e-mail (telefone, formulário).

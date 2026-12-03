Nota 2 - melhoria/continuação

Concordo com os cinco pontos. Eles transformam o projeto de um sistema experimental multiagente em uma infraestrutura operacional que pode ser efetivamente auditada e aprimorada.

Mas acrescentaria outros três pontos que considero igualmente importantes:

- **Controle de regressão:** reduzir o consumo de tokens não pode reduzir a qualidade das investigações.
- **Controle de autonomia:** o Maestro não pode alterar os próprios critérios de sucesso para declarar que cumpriu uma meta.
- **Reprodutibilidade:** precisamos conseguir reproduzir uma investigação utilizando as mesmas evidências, versões de protocolos e regras.

## **1. KPIs operacionais**

Eu estabeleceria quatro grupos de indicadores obrigatórios.

| Indicador                                             | Meta inicial proposta |
| ----------------------------------------------------- | --------------------- |
| Redução de tokens por estabelecimento após otimização | ≥ 30%                 |
| Tarefas resolvidas sem IA                             | ≥ 80%                 |
| Precisão da identificação empresarial                 | ≥ 98%                 |
| Precisão da associação de sites                       | ≥ 95%                 |
| Afirmações factuais sustentadas por evidências        | 100%                  |
| Taxa de rejeição pelos avaliadores                    | ≤ 5%                  |
| Taxa de duplicidade                                   | ≤ 1%                  |
| Custo adicional com APIs                              | R$ 0                  |
| Recuperação de tarefas interrompidas em testes        | 100%                  |
| Redução de qualidade após otimização                  | ≤ 1 ponto percentual  |

Essas metas seriam provisórias, sujeitas à validação do piloto. Não estabeleceria um limite absoluto de tokens antes de conhecermos o consumo real.

## **2. Como medir a evolução do sistema**

Imagine o seguinte cenário hipotético após seis ciclos de otimização:

### **Consumo médio por estabelecimento**

Inicial

# **12.000**

tokens

Após otimizações

# **1.500**

tokens

03,5 mil7 mil10,5 mil14 milInicial123456

### **Participação do processamento determinístico**

0%25%50%75%100%Inicial123456

Cenário ilustrativo de evolução desejada, não previsão de desempenho.

Nesse cenário, o sistema teria reduzido seu consumo de tokens em 87,5%.

Entretanto, essa evolução só seria considerada válida se a precisão das investigações permanecesse praticamente igual ou melhorasse.

## **3. Separação real dos ambientes**

Aqui eu iria além de Dev e Ops. Criaria três ambientes distintos.

**LAB — Experimentação**

Novos modelos, protocolos e estratégias de investigação.

Banco isolado · Amostras controladas · Testes de hipóteses

Validação experimental

**DEV — Engenharia**

Implementação e integração das melhorias aprovadas.

Banco de testes · Testes automatizados · Revisão de código

Testes, aprovação e publicação

**OPS — Produção**

Investigação contínua dos estabelecimentos reais.

Banco operacional · Filas persistentes · Versões estáveis

O Maestro de desenvolvimento poderia estar trabalhando em uma nova versão do protocolo de investigação de restaurantes enquanto a operação continua utilizando a versão anterior normalmente.

## **4. Complemento para enviar ao Maestro**

Eu enviaria o seguinte como um adendo obrigatório ao prompt anterior, sem substituir os requisitos já estabelecidos.

# ADENDO 01 — GOVERNANÇA OPERACIONAL, EFICIÊNCIA E CONTROLE DE QUALIDADE

Este documento complementa os requisitos originais do projeto e possui caráter obrigatório.

Incorpore seus requisitos ao PRD, à arquitetura, aos protocolos operacionais e aos critérios de aceitação.

## 22. Métrica primária de eficiência operacional

A eficiência por estabelecimento investigado deverá ser considerada um dos principais indicadores de sucesso do projeto desde o primeiro dia.

Implemente telemetria granular para medir:

- Tokens de entrada.
- Tokens de saída.
- Tokens consumidos em coordenação.
- Tokens consumidos em investigação.
- Tokens consumidos em avaliação.
- Tokens consumidos em retrabalho.
- Consumo por agente, modelo e provedor.
- CPU-hora.
- GPU-hora.
- GB-hora de RAM.
- Consumo energético medido ou estimado, distinguindo ambos.
- Tempo total de investigação.
- Quantidade de requisições externas.
- Quantidade de tentativas.
- Quantidade de tarefas determinísticas.
- Quantidade de tarefas dependentes de IA.
- Custo financeiro adicional.

Quando um provedor não disponibilizar métricas exatas de tokens, registre o consumo como estimado ou indisponível.

Nunca apresente estimativas como medições reais.

Calcule indicadores por:

- Estabelecimento.
- Categoria empresarial.
- Cidade.
- Protocolo.
- Agente.
- Modelo.
- Provedor.
- Fonte de informação.
- Versão do sistema.

Os custos de investigações malsucedidas, rejeitadas, interrompidas e refeitas também deverão ser contabilizados.

O indicador principal deverá considerar o custo total das investigações realizadas dividido pela quantidade de estabelecimentos que atingiram o padrão de qualidade exigido.

Não permita que o sistema reduza artificialmente os indicadores descartando tarefas malsucedidas.

## 23. Baseline operacional e evolução

Utilize a amostra piloto de 300 estabelecimentos para estabelecer uma baseline inicial.

Registre:

- Consumo médio de tokens.
- Mediana e percentil 95 de consumo.
- Tempo médio de investigação.
- Recursos computacionais utilizados.
- Precisão das classificações.
- Precisão da associação de identidades.
- Qualidade das evidências.
- Taxa de rejeição.
- Taxa de retrabalho.
- Profundidade das investigações.
- Cobertura dos campos aplicáveis.

Estabeleça metas de otimização após a obtenção da baseline.

Metas preliminares:

- Reduzir em pelo menos 30% o consumo médio de tokens após os primeiros ciclos relevantes de otimização.
- Buscar pelo menos 80% das tarefas operacionais resolvidas deterministicamente.
- Manter custo adicional com APIs em R$ 0.
- Impedir regressões superiores a 1 ponto percentual nas métricas críticas de qualidade, respeitando a incerteza estatística das avaliações.

Essas metas não representam resultados previamente comprovados.

Alterações nos limites e critérios exigem justificativa técnica, registro e aprovação humana.

## 24. Governança de fontes e prevenção de bloqueios

Implemente um gerenciador central de fontes.

Nenhum agente deverá realizar requisições externas ignorando esse componente.

Cada fonte deverá possuir configuração individual contendo:

- Limite de requisições por minuto.
- Limite de requisições por hora.
- Limite diário.
- Limite de concorrência.
- Intervalo mínimo entre requisições.
- Política de cache.
- Política de armazenamento.
- Política de novas tentativas.
- Restrições contratuais.
- Licença.
- Condições de suspensão.
- Histórico de incidentes.

Implemente:

- Rate limiting centralizado.
- Backoff exponencial com jitter.
- Respeito ao cabeçalho Retry-After.
- Circuit breakers.
- Timeout.
- Filas específicas por fonte.
- Quarentena automática.
- Detecção de falhas recorrentes.
- Suspensão preventiva.
- Reativação controlada.
- Monitoramento de alterações nas condições de utilização.

A rotação de fontes deverá significar a utilização de fontes alternativas independentes e autorizadas.

Não utilize rotação de contas, proxies, IPs, identidades ou credenciais para contornar limites, bloqueios ou mecanismos de proteção.

Quando uma fonte apresentar CAPTCHA, bloqueio explícito ou indicação de acesso não autorizado, suspenda a coleta correspondente.

O sistema deverá conseguir continuar parcialmente operacional mesmo quando uma fonte importante estiver indisponível.

## 25. Versionamento de schemas e contratos

Todos os contratos de dados deverão possuir versionamento explícito.

Exemplos:

- establishment_v1
- investigation_v1
- evidence_v1
- opportunity_v1
- agent_task_v1
- agent_result_v1
- protocol_v1

Implemente:

- Validação automatizada de schemas.
- Migrações versionadas.
- Registro das versões utilizadas.
- Compatibilidade retroativa quando viável.
- Adaptadores para formatos antigos.
- Testes de migração.
- Backup antes de alterações críticas.
- Estratégias de rollback ou restauração.
- Detecção de alterações incompatíveis.

Cada investigação deverá registrar as versões de:

- Schema.
- Protocolo.
- Motor de regras.
- Modelo de IA.
- Prompt.
- Extrator.
- Código operacional.
- Critérios de avaliação.

Relatórios históricos não deverão ser silenciosamente recalculados ou sobrescritos por versões mais recentes.

Preserve o histórico original e permita gerar novas interpretações separadamente.

## 26. Isolamento de ambientes

Crie três ambientes independentes.

### LAB — Experimentação

Responsável por:

- Testar modelos.
- Investigar novas fontes.
- Desenvolver hipóteses.
- Experimentar protocolos.
- Avaliar estratégias alternativas.

Utilize amostras isoladas, dados sintéticos ou cópias autorizadas e controladas.

### DEV — Engenharia

Responsável por:

- Desenvolvimento.
- Correção de bugs.
- Implementação de funcionalidades.
- Testes unitários.
- Testes de integração.
- Testes de regressão.
- Validação de migrações.

Não utilize diretamente o banco operacional.

### OPS — Produção

Responsável por:

- Investigação real.
- Processamento contínuo.
- Persistência de informações.
- Monitoramento territorial.
- Atualização de estabelecimentos.

Utilize exclusivamente versões aprovadas.

Separe entre os ambientes:

- Bancos de dados.
- Filas.
- Credenciais.
- Configurações.
- Diretórios de trabalho.
- Logs.
- Permissões.
- Processos.
- Artefatos de execução.

Agentes operacionais não deverão possuir permissões de escrita nos ambientes de desenvolvimento ou experimentação.

Agentes de desenvolvimento não deverão possuir acesso irrestrito de escrita ao banco de produção.

O fluxo de promoção deverá seguir:

LAB → DEV → validação → aprovação → OPS.

## 27. Critérios objetivos de expansão territorial

Uma cidade somente poderá ser declarada consolidada quando atingir critérios mensuráveis.

Metas preliminares:

| Indicador                                               | Critério                                    |
| ------------------------------------------------------- | ------------------------------------------- |
| Processamento da base cadastral elegível                | ≥ 95%                                       |
| Investigação inicial dos estabelecimentos identificados | ≥ 90%                                       |
| Precisão da identificação empresarial                   | ≥ 98%                                       |
| Precisão da associação de sites                         | ≥ 95%                                       |
| Afirmações factuais com evidências válidas              | 100%                                        |
| Taxa de rejeição inicial dos avaliadores                | ≤ 5%                                        |
| Taxa de duplicidade                                     | ≤ 1%                                        |
| Tarefas determinísticas                                 | ≥ 80%                                       |
| Consumo de tokens                                       | Dentro do orçamento aprovado após benchmark |
| Custo adicional com APIs                                | R$ 0                                        |
| Incidentes críticos não resolvidos                      | Zero                                        |

A cobertura deverá possuir denominadores explicitamente definidos.

Não confunda 95% dos registros cadastrais elegíveis processados com 95% de todos os estabelecimentos reais da cidade.

Quando o universo real for desconhecido, informe essa limitação.

Avalie a cobertura também por categoria, bairro e tipo de estabelecimento, evitando que resultados agregados escondam lacunas importantes.

Não permita que o sistema declare uma cidade consolidada apenas por ter encerrado sua fila de tarefas.

A expansão para outra cidade deverá respeitar critérios aprovados pelo operador.

## 28. Sistema de controle de regressão

Crie um conjunto permanente de estabelecimentos de referência, denominado Golden Dataset.

Esse conjunto deverá possuir:

- Identidades verificadas manualmente.
- Sites corretamente associados.
- Evidências revisadas.
- Categorias confirmadas.
- Funcionalidades digitais identificadas.
- Casos ambíguos.
- Casos negativos.
- Empresas com pouca presença digital.
- Empresas com nomes semelhantes.
- Empresas com múltiplas filiais.

Separe amostras utilizadas no desenvolvimento de regras das amostras independentes utilizadas para validação.

Toda alteração relevante deverá passar por avaliação comparativa.

Nenhuma otimização deverá ser promovida para produção caso:

- Aumente erros críticos de identidade.
- Introduza afirmações sem evidências.
- Reduza significativamente a cobertura de campos.
- Aumente falsos positivos.
- Reduza a capacidade de detectar oportunidades.
- Apresente regressões superiores aos limites aprovados.

Reduzir tokens omitindo etapas importantes não deverá ser considerado uma otimização válida.

## 29. Aprendizado institucional controlado

Crie um ciclo formal de aperfeiçoamento operacional.

1. Investigadores identificam padrões recorrentes.
2. Avaliadores verificam os padrões.
3. Maestro analisa relevância e frequência.
4. LAB testa hipóteses.
5. DEV implementa regras e ferramentas.
6. Testes verificam precisão e desempenho.
7. Avaliadores independentes verificam regressões.
8. Alterações aprovadas são promovidas para OPS.
9. Telemetria mede os ganhos reais.
10. Resultados são registrados na base de conhecimento.

Cada nova regra deverá possuir:

- Identificador.
- Versão.
- Descrição.
- Evidências de origem.
- Autor.
- Revisor.
- Testes.
- Precisão estimada.
- Limitações conhecidas.
- Data de aprovação.
- Estratégia de reversão.

O sistema poderá propor melhorias automaticamente, mas não deverá aprovar unilateralmente alterações que modifiquem seus próprios critérios de sucesso, permissões ou mecanismos de auditoria.

## 30. Governança de agentes e provedores

Implemente um registro central de agentes contendo:

- Identificador.
- Papel.
- Modelo.
- Provedor.
- Capacidades.
- Ferramentas autorizadas.
- Limites operacionais.
- Estado.
- Histórico de tarefas.
- Taxa de sucesso.
- Taxa de rejeição.
- Consumo de recursos.
- Disponibilidade.

Implemente estratégias de escalonamento por complexidade:

1. Regra determinística.
2. Modelo local leve.
3. Investigador especializado.
4. Avaliador intermediário.
5. Maestro central.
6. Revisão humana, quando necessária.

Não utilize modelos avançados quando uma camada inferior puder resolver a tarefa com qualidade equivalente.

Não utilize contas adicionais para contornar cotas de provedores.

Respeite as modalidades autorizadas de automação de cada ferramenta.

Caso todos os provedores externos fiquem indisponíveis, a operação determinística deverá continuar funcionando e as tarefas dependentes de IA deverão permanecer em filas persistentes.

## 31. Auditoria e reprodutibilidade

Toda investigação deverá produzir um registro rastreável contendo:

- Identificador da investigação.
- Estabelecimento investigado.
- Evidências utilizadas.
- Datas.
- Agentes envolvidos.
- Protocolos utilizados.
- Versões de ferramentas.
- Resultado inicial.
- Resultado avaliado.
- Correções realizadas.
- Motivo de encerramento.
- Recursos consumidos.

Preserve evidências na medida permitida pelas respectivas licenças e políticas de armazenamento.

Quando o armazenamento integral não for permitido, registre referências e metadados autorizados.

O sistema deverá permitir reproduzir o processamento determinístico de uma investigação histórica quando as entradas necessárias estiverem disponíveis.

Para processos dependentes de IA, preserve rastreabilidade suficiente para comparar resultados, reconhecendo que uma reprodução exata nem sempre será possível.

## 32. Documentação adicional obrigatória

Adicione aos documentos definidos anteriormente:

- KPI_SPEC.md
- BASELINE.md
- SOURCE_GOVERNANCE.md
- RATE_LIMIT_POLICY.md
- ENVIRONMENTS.md
- SCHEMA_VERSIONING.md
- MIGRATION_POLICY.md
- GOLDEN_DATASET.md
- REGRESSION_POLICY.md
- CITY_EXPANSION_CRITERIA.md
- AGENT_REGISTRY.md
- RELEASE_POLICY.md

## 33. Restrições de governança

O Maestro deverá ser capaz de propor melhorias nos processos, mas não poderá unilateralmente:

- Redefinir métricas para melhorar artificialmente resultados.
- Reduzir critérios de qualidade.
- Excluir falhas das estatísticas.
- Alterar limites financeiros.
- Expandir permissões.
- Desabilitar auditorias.
- Apagar evidências para ocultar erros.
- Promover alterações não validadas.
- Contornar restrições de fontes.
- Declarar metas cumpridas sem evidências.

Os indicadores deverão ser calculados por componentes determinísticos e auditáveis, sempre que possível.

**O sucesso do projeto será medido pela capacidade de aumentar simultaneamente a cobertura territorial, a confiabilidade das informações e a eficiência operacional, preservando o orçamento de custo adicional zero.**

## **5. O indicador mais importante de todos**

Eu criaria uma métrica denominada **Custo por Estabelecimento Validado (CEV)**.

Ela não seria necessariamente financeira, mas um conjunto de indicadores normalizados por investigação aprovada.

\\[ CEV\_{\text{tokens}} = \frac{\text{Total de tokens consumidos}} {\text{Estabelecimentos validados}} \\]

Por exemplo:

| Indicador                           | Agente A | Agente B |
| ----------------------------------- | -------- | -------- |
| Estabelecimentos investigados       | 100      | 100      |
| Tokens consumidos                   | 500.000  | 700.000  |
| Estabelecimentos aprovados          | 50       | 95       |
| Taxa de aprovação                   | 50%      | 95%      |
| Tokens por estabelecimento validado | 10.000   | 7.368    |
| Eficiência relativa                 | Inferior | Superior |

Embora o agente B consuma mais tokens no total, ele é mais eficiente.

O mesmo cálculo seria aplicado ao tempo, CPU, GPU, memória e requisições externas.

Isso evitaria que o Maestro confundisse um modelo barato com um modelo eficiente.


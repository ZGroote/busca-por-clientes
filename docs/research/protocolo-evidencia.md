# Protocolo de Evidência e Segmentos Iniciais (F0-10 — Parte B)

- **Data de elaboração / acesso às referências:** 2026-12-03
- **Versão do protocolo:** `v0.1-piloto`
- **Escopo:** Definição de critérios de evidência, associação de identidade (entity resolution), regras para os 7 estados obrigatórios (§9 do brief), anti-padrões de falso positivo/negativo e protocolos específicos para 3 segmentos prioritários do §8 (Restaurante, Barbearia/Salão de Beleza e Clínica).
- **Status de verificação:** Documento normativo baseado na leitura do brief (`docs/brief/01-prompt-original.md`, seções §6, §7, §8, §9 e §10) e em especificações públicas de formatos (schema.org, WhatsApp Click-to-Chat, Receita Federal/CNPJ). **Lido** (não testado em dados reais de empresas nesta etapa, conforme regra 14 do `AGENTS.md`).

---

## 1. Estrutura mínima de um registro de evidência (§9)

Nenhuma afirmação sobre um estabelecimento pode ser aceita sem registro estruturado. Todo atributo coletado deve carregar:

| Campo | Obrigatório | Descrição |
|---|---|---|
| `fonte` | Sim | Nome padronizado da fonte (ex.: `site_proprio`, `osm`, `receita_federal`, `diretorio_x`). |
| `url` | Quando aplicável | URL exata onde o sinal foi observado (com timestamp ou snapshot se volátil). |
| `data_coleta` | Sim | Timestamp ISO-8601 (`YYYY-MM-DDTHH:MM:SS-03:00`). |
| `metodo_obtencao` | Sim | Ex.: `http_get_html`, `json_ld`, `rdap_whois`, `api_publica`, `revisao_manual`. |
| `evidencia` | Sim | Trecho literal curto (ex.: CNPJ no rodapé, link `wa.me/...`, meta tag, título) ou hash/caminho do snapshot salvo pelo gerente. |
| `agente_responsavel` | Sim | Identificador do worker determinístico ou agente investigador. |
| `nivel_confianca` | Sim | `alta`, `media` ou `baixa`, derivada deterministicamente das regras de associação (§3). |
| `versao_protocolo` | Sim | Ex.: `v0.1-piloto`. |
| `estado_validacao` | Sim | Um dos 7 estados obrigatórios (§4). |

**Regra de ouro (§9):** Ausência de evidência **nunca** equivale a evidência de ausência.
- Incorreto: *"Não possui sistema de agendamento."*
- Correto: *"Não foi localizado sistema público de agendamento nas fontes investigadas (`não localizado`)."*

---

## 2. O que conta como evidência por sinal

| Sinal | O que conta como evidência válida | O que **não** conta como evidência |
|---|---|---|
| **Site próprio** | Resposta HTTP 200 (ou redirecionamento 301/302 para domínio próprio ativo) com conteúdo institucional da empresa; domínio próprio (ex.: `.com.br`, `.com`, `.med.br`) exibindo identidade verificável (nome + endereço/CNPJ/telefone). | Página estacionada (*parked domain*), erro 404/5xx, página de construtor vazia, link em diretório sem verificação de abertura, ou apenas perfil em agregador (ex.: Linktree sozinho não é site próprio). |
| **Rede social** | Perfil público acessível (sem login, quando a fonte permitir) ou URL oficial explicitamente linkada a partir do site próprio/Google Business/OSM, contendo nome da empresa + cidade/endereço ou link recíproco para o site. | Apenas menção em post de terceiros, hashtag, página não oficial/check-in gerado por usuários, ou perfil homônimo sem vínculo geográfico. |
| **Google Business (GBP)** | Ficha pública com nome, categoria, endereço completo e coordenadas compatíveis com o município/bairro do estabelecimento (quando obtida por meio autorizado/manual, respeitando termos do Google). | Resultado genérico de busca sem abrir/confirmar endereço, ou pin de bairro/rua sem ficha comercial. |
| **Agendamento online** | Link ativo ou widget embutido em página da empresa (ou perfil oficial em plataforma pública de agendamento) que permita escolher serviço/profissional/horário sem necessidade de troca manual de mensagens. **Não** realizar agendamento fictício. | Apenas botão de WhatsApp ou formulário genérico de "Fale Conosco" (isso é contato/atendimento, não sistema de agendamento). |
| **Delivery** | Loja pública ativa em plataforma de delivery (ex.: iFood, Aiqfome, Cardápio Web, Anota AI, Goomer, OlaClick, site próprio com carrinho/pedido) vinculada ao endereço/nome da empresa, com cardápio ou opção de pedido visível. | Apenas imagem estática de cardápio em PDF/Instagram sem fluxo de pedido (conta como *catálogo digital*, não *delivery*). |
| **WhatsApp comercial publicado** | Link `https://wa.me/<numero>`, `https://api.whatsapp.com/send?phone=<numero>`, botão oficial de WhatsApp no site/bio, ou número explicitamente rotulado como "WhatsApp" pela própria empresa em canal oficial. **Nunca** enviar mensagem ou testar via API não oficial. | Telefone fixo ou celular listado apenas na Receita Federal sem indicação pública de uso no WhatsApp (pode ser telefone do contador). |

*Referências lidas (2026-12-03):*
- WhatsApp Click-to-Chat (`wa.me` / `api.whatsapp.com/send`): https://faq.whatsapp.com/5913398998672934 (lido)
- Schema.org `LocalBusiness` / `sameAs` / `telephone`: https://schema.org/LocalBusiness (lido)

---

## 3. Regras de associação de identidade (Entity Resolution)

Para associar um sinal digital ao estabelecimento correto da base territorial (evitando misturar empresas), classifica-se o vínculo por **âncoras de identidade**:

### 3.1 Hierarquia de âncoras

1. **Âncora Forte (determinística — suficiência isolada):**
   - **CNPJ exato** (14 dígitos) publicado no rodapé do site, página "Sobre", política de privacidade, nota/termo ou ficha oficial, batendo com o CNPJ da base da Receita Federal.
   - **Link recíproco verificado:** site já confirmado pelo CNPJ linka explicitamente para a rede social, delivery, agendamento ou WhatsApp.

2. **Âncora Média (exige combinação de pelo menos 2 sinais independentes):**
   - **Endereço comercial normalizado** (logradouro + número + município) idêntico ou dentro de raio compatível (ex.: mesmo quarteirão/edifício).
   - **Telefone comercial publicado pela própria empresa** (normalizado com DDD) batendo com outro canal já associado (cuidado: telefone da Receita Federal frequentemente pertence ao escritório de contabilidade — **não** usar telefone da Receita isoladamente como prova forte).
   - **Nome fantasia / marca distintiva** + **município (São Carlos-SP)** + **categoria/CNAE compatível**.

3. **Âncora Fraca (nunca suficiente sozinha):**
   - Apenas nome genérico (ex.: "Barbearia do João", "Restaurante Sabor Caseiro", "Clínica Vida").
   - Apenas e-mail genérico (`@gmail.com`) ou domínio de terceiro sem endereço.

### 3.2 Matriz de decisão de associação

| Evidências coincidentes | Nível de confiança | Estado resultante (se ativo) |
|---|---|---|
| CNPJ exato no canal OU link recíproco a partir de canal com CNPJ | `alta` | `confirmado` |
| Nome + Endereço (logradouro + número + cidade) + Categoria compatível | `alta` | `confirmado` |
| Nome distintivo + Cidade + Telefone publicado em outro canal oficial | `media` | `provável` |
| Nome + Bairro/Cidade sem número de endereço nem telefone/CNPJ | `baixa` | `provável` (marcar para revisão) |
| Dois canais com mesmo nome/endereço apontando CNPJs ou donos diferentes | `baixa` | `conflitante` |

---

## 4. Critérios para os 7 estados obrigatórios (§9)

| Estado | Quando aplicar | Exemplo concreto |
|---|---|---|
| `confirmado` | Há evidência direta, verificável, dentro da janela de validade, associada por âncora forte (ou 2+ âncoras médias concordantes) e sem contradição. | Site HTTP 200 exibindo o CNPJ exato da empresa no rodapé e endereço em São Carlos-SP. |
| `provável` | Há indício consistente (ex.: nome + cidade + categoria), mas falta âncora forte (CNPJ/endereço exato/link recíproco) para certeza plena. | Perfil em diretório com mesmo nome fantasia e bairro, mas sem número de porta nem CNPJ. |
| `não localizado` | As fontes previstas no protocolo do segmento foram efetivamente consultadas e não retornaram evidência do sinal. **Não significa que não existe.** | Busca no site próprio e nas fontes autorizadas não encontrou link de agendamento online. |
| `não verificado` | A fonte ou checagem não pôde ser executada (ex.: bloqueio/termos proibitivos, login obrigatório, timeout, fonte fora do ar, ou fora do escopo do piloto). | Instagram exige login para ver postagens recentes; frequência de publicação fica `não verificado`. |
| `conflitante` | Duas ou mais fontes confiáveis trazem informações incompatíveis sobre o mesmo sinal (ex.: dois sites diferentes reivindicando o mesmo endereço/nome, ou endereço divergente entre site e Receita). | Site exibe endereço na Rua A, enquanto ficha pública recente exibe Rua B sem indicação de mudança. |
| `desatualizado` | A evidência existe, mas ultrapassou a janela de validade proposta para o protocolo do segmento (ou apresenta sinais claros de abandono/domínio expirado/copyright muito antigo sem atividade). | Última captura ou publicação verificável tem mais de 18 meses *(prazo proposto para o piloto, sujeito a calibração)* ou site retornou `NXDOMAIN` após já ter sido `confirmado`. |
| `não aplicável` | O sinal não faz sentido para a natureza operacional daquele estabelecimento/segmento. | "Delivery de refeições" para uma clínica odontológica; "Agendamento de consultas" para um restaurante de buffet por quilo sem reservas. |

---

## 5. Anti-padrões (o que evitar e como detectar)

| Anti-padrão | Risco | Regra determinística / de revisão para mitigar |
|---|---|---|
| **Homônimo** | Associar site/rede de empresa homônima de outra cidade (ex.: São Carlos-SC vs. São Carlos-SP, ou capital). | Exigir conferência de **UF (`SP`) + Município (`São Carlos`)** ou **DDD `16`** antes de promover acima de `provável`. |
| **Franquia / Rede nacional** | Atribuir o site corporativo nacional (ex.: `franquia.com.br`) como se fosse infraestrutura própria desenvolvida pela unidade local, ou confundir canais da matriz com os da loja. | Registrar separadamente `escopo_canal`: `unidade_local` vs. `rede_franquia`. Se o site for nacional, só marcar como da unidade se houver página específica da unidade (ex.: `/unidades/sao-carlos`) ou localizar o canal local. |
| **Filial (mesma raiz de CNPJ)** | Misturar dados da matriz (0001) com filial (0002, 0003) no mesmo município. | Validar os **14 dígitos** do CNPJ (não apenas os 8 dígitos da raiz) e cruzar com o **endereço da unidade** (logradouro + número). |
| **Página abandonada / domínio estacionado** | Marcar empresa como "tem site ativo" quando o domínio redireciona para estacionamento de anúncios, erro 404/500 ou página de "em construção". | Verificar HTTP status 200, tamanho mínimo de texto útil, ausência de assinaturas de *parked domain* (ex.: Sedo, Dan.com, GoDaddy Parked, "Domínio à venda") e presença do nome da empresa no HTML. Caso contrário, marcar `desatualizado` ou `não localizado`. |
| **Telefone do contador (Receita Federal)** | Usar o telefone da base da Receita como WhatsApp comercial da empresa. | Tratar telefone da Receita apenas como dado cadastral (`fonte: receita_federal`). Nunca promover a `WhatsApp comercial` sem publicação explícita pela própria empresa. |
| **Falsa ausência** | Concluir "não tem site" apenas porque não apareceu no Common Crawl ou no OSM. | Sempre usar `não localizado` (nunca "inexistente") e registrar quais fontes foram efetivamente consultadas. |

---

## 6. Protocolos específicos por segmento (§8)

Os 3 protocolos abaixo seguem integralmente os 10 itens obrigatórios do §8 do brief (`docs/brief/01-prompt-original.md`, linhas 352–364).

### 6.1 Protocolo: Restaurante (`seg_restaurante_v0.1`)

- **Informações prioritárias:** Nome fantasia, endereço comercial + horário de funcionamento, cardápio digital, canais de pedido/delivery (próprio ou marketplace), WhatsApp comercial publicado, telefone.
- **Informações secundárias:** Site institucional próprio, redes sociais ativas, sistema de reservas de mesa, identidade visual, avaliações/presença em diretórios públicos.
- **Funcionalidades digitais esperadas:** Cardápio legível em celular (não apenas PDF pesado), canal de pedido online (próprio ou agregador), link direto de WhatsApp, localização/horários claros.
- **Fontes relevantes:** Receita Federal (CNAE 5611-2/*), OpenStreetMap (`amenity=restaurant`), site próprio, plataformas públicas de cardápio/delivery (quando permitido pelos termos), diretórios locais autorizados.
- **Indicadores:** Presença de cardápio digital (`sim/não localizado`), canal de delivery próprio vs. marketplace, presença de site com HTTPS, consistência de endereço/horário entre canais.
- **Critérios de avaliação:** Canal só é `confirmado` com CNPJ ou endereço completo em São Carlos-SP. Diferenciar claramente *cardápio estático* de *sistema de pedido online*.
- **Padrões conhecidos (hipóteses a medir no piloto):** Verificar no piloto qual proporção opera sem domínio próprio (usando apenas agregador de links/Instagram + plataformas de delivery/cardápio como iFood, Aiqfome, Anota AI, Cardápio Web + WhatsApp) vs. site institucional próprio.
- **Oportunidades potenciais (hipóteses a validar):** Dependência exclusiva de marketplace de delivery sem canal próprio de pedidos; cardápio apenas em imagem/PDF ilegível no celular; ausência de canal digital localizado para pedidos ou reservas.
- **Critérios de encerramento:** Todas as fontes autorizadas consultadas; todos os sinais prioritários classificados em um dos 7 estados; evidências anexadas sem conflitos não resolvidos.
- **Frequência de atualização (proposta inicial para o piloto, sujeita a calibração):** A cada 90 dias (segmento sujeito a maior rotatividade de horários, cardápio e encerramento de atividades).

---

### 6.2 Protocolo: Barbearia / Salão de Beleza (`seg_barbearia_salao_v0.1`)

- **Informações prioritárias:** Nome comercial, endereço + horários, sistema de agendamento online (ou canal principal de marcação), WhatsApp comercial publicado, lista de serviços/preços publicada.
- **Informações secundárias:** Site próprio, redes sociais (portfólio visual), clube de assinatura/fidelidade publicado, localização em mapas.
- **Funcionalidades digitais esperadas:** Agendamento online com escolha de serviço/profissional/horário (ex.: Booksy, Trinks, AppBarber, Fresha, Calendly ou sistema próprio) ou botão claro de WhatsApp + tabela de serviços.
- **Fontes relevantes:** Receita Federal (CNAE 9602-5/01), OpenStreetMap (`shop=hairdresser`, `shop=beauty`), site próprio, plataformas públicas de agendamento (quando permitido pelos termos), diretórios locais autorizados.
- **Indicadores:** Possui agendamento automatizado (`confirmado` / `não localizado`), canal de agendamento concentrado exclusivamente em WhatsApp, presença de tabela de serviços pública, presença de site próprio.
- **Critérios de avaliação:** Não confundir botão de WhatsApp com sistema de agendamento. Validar unidade local (barbearias frequentemente têm nomes comuns como "Barbearia Clássica" — aplicar regra anti-homônimo com rigor).
- **Padrões conhecidos (hipóteses a medir no piloto):** Verificar no piloto a proporção de uso de agendamento manual via WhatsApp/Instagram vs. plataformas verticais (ex.: AppBarber, Trinks, Booksy) ou site próprio.
- **Oportunidades potenciais (hipóteses a validar):** Agendamento aparentemente concentrado em WhatsApp sem automação pública identificada; ausência de página pública com serviços, preços e horários; presença digital fragmentada.
- **Critérios de encerramento:** Sinais prioritários (identidade, agendamento, WhatsApp, serviços) classificados nos 7 estados com evidência e verificação anti-homônimo.
- **Frequência de atualização (proposta inicial para o piloto, sujeita a calibração):** A cada 120 dias.

---

### 6.3 Protocolo: Clínica (`seg_clinica_v0.1`)

- **Informações prioritárias:** Nome da clínica, especialidades atendidas, endereço comercial + horários, canal de agendamento (portal próprio, Doctoralia/BoaConsulta/iClinic ou WhatsApp), convênios/planos aceitos (se publicados), telefone/WhatsApp comercial.
- **Informações secundárias:** Site institucional (HTTPS, responsividade, acessibilidade), telemedicina/portal do paciente, redes sociais. *(Não coletar nomes nem registros profissionais de pessoas físicas — dado pessoal, conforme ADR-008.)*
- **Funcionalidades digitais esperadas:** Site institucional claro com especialidades e convênios, agendamento online ou pré-agendamento estruturado, canais de atendimento acessíveis, HTTPS válido.
- **Fontes relevantes:** Receita Federal (CNAE 8630-5/*), CNES (Cadastro Nacional de Estabelecimentos de Saúde — base pública do Ministério da Saúde), OpenStreetMap (`amenity=clinic`, `amenity=doctors`, `amenity=dentist`), site próprio, diretórios médicos públicos autorizados.
- **Indicadores:** Presença de site próprio com HTTPS, existência de agendamento online vs. apenas telefone/WhatsApp, clareza de especialidades/convênios, presença de portal de resultados/paciente.
- **Critérios de avaliação:** Atenção redobrada à **LGPD** e ao **ADR-008**: coletar **apenas dados institucionais da pessoa jurídica** (clínica), **nunca** coletar dados de pacientes nem nomes ou registros profissionais (CRM/CRO/CRP etc.) de profissionais pessoas físicas. Distinguir clínica (PJ) de consultório individual de profissional autônomo; validar CNPJ/CNES e endereço exato.
- **Padrões conhecidos (hipóteses a medir no piloto):** Verificar no piloto a distribuição entre sites institucionais sem agendamento integrado (direcionando para WhatsApp/telefone) vs. clínicas que utilizam widgets/portais de agendamento (ex.: Doctoralia, Feegow, iClinic, TuoTempo).
- **Oportunidades potenciais (hipóteses a validar):** Clínica sem site próprio localizado ou sem HTTPS; ausência de agendamento online público; falta de lista clara de especialidades e convênios no site; site não responsivo.
- **Critérios de encerramento:** Identidade (CNPJ/endereço) validada, site/agendamento/atendimento classificados nos 7 estados com evidência, e revisão de conformidade LGPD/ADR-008.
- **Frequência de atualização (proposta inicial para o piloto, sujeita a calibração):** A cada 180 dias.

*Referência lida (2026-12-03):*
- CNES (Cadastro Nacional de Estabelecimentos de Saúde — dados públicos): https://cnes.datasus.gov.br/ (lido)
- LGPD (Lei nº 13.709/2018): https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm (lido)

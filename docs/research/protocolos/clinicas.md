# Protocolo de Segmento — `clinicas` (Clínicas Médicas e Ambulatoriais)

Alinhado a `config/segmentos.toml` (`clinicas`: CNAEs `8630501`, `8630502`, `8630506`, `8630507`, `8630599`).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **Google Business Profile** | Crítico | Principal ponto de partida da busca do paciente ("clínica + especialidade + cidade"), avaliações, endereço e botão de agendamento |
| **Site próprio** | Crítico | Credibilidade institucional, corpo clínico (CRM/RQE), especialidades, convênios aceitos, preparo de exames e portal de resultados |
| **WhatsApp Business** | Crítico | Triagem de convênios, envio de guias/pedidos médicos e confirmação de consultas |
| **Plataforma de agendamento em saúde** | Alto | Marcação online 24/7 com integração ao Google (ex.: Doctoralia, BoaConsulta, iClinic, Feegow, Amplimed, Shosp) |
| **Instagram** | Médio | Educação em saúde (respeitando normas de publicidade médica) e apresentação da estrutura |
| **Marketplace / Delivery** | Não aplicável | Não se aplica ao serviço clínico ambulatorial |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online** integrado ao site ou via plataforma de saúde (escolha de especialidade/médico e horário).
2. **Lista clara de especialidades, corpo clínico e convênios aceitos**.
3. **Portal do paciente / resultados de exames online** (especialmente para clínicas com exames complementares, CNAE `8630502`).
4. **Canal direto de WhatsApp** e telefone clicável (`tel:`) para agendamento assistido.
5. **Conformidade técnica e confiança**: HTTPS válido, página de política de privacidade (LGPD), responsivo para mobile e JSON-LD `MedicalClinic`.

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Agendamento em saúde (terceiros)** | `href`, `iframe[src]` ou `script[src]` contendo: `doctoralia.com.br`, `widget.doctoralia.com.br`, `boaconsulta.com`, `agendamento.iclinic.com.br`, `feegowclinic.com.br`, `app.feegow.com`, `amplimed.com.br`, `shosp.com.br`, `clinicorp.com`, `imedicina.com.br` |
| **Agendamento próprio** | `<form>` ou `<a href>` com `/agend`, `/marcar-consulta`, `/consultas`, `/pre-agendamento` |
| **Resultados de exames / portal** | `a[href]` ou `iframe[src]` com `/resultados`, `/exames`, `/portal-paciente`, `laudos`, `shift.com.br`, `pixeon.com` |
| **Convênios e especialidades** | Links ou seções com `/convenios`, `/planos`, `/especialidades`, `/corpo-clinico`, `/equipe` |
| **WhatsApp e telefone** | `a[href]` com `wa.me/`, `api.whatsapp.com/send` e `tel:` |
| **LGPD / Privacidade** | `a[href]` contendo `/privacidade`, `/politica-de-privacidade`, `/lgpd` |
| **Dados estruturados** | `<script type="application/ld+json">` com `"@type": "MedicalClinic"` ou `"MedicalOrganization"` ou `"Physician"` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, HTTP 200 |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Ausência de agendamento online:** *Hipótese:* pacientes que pesquisam fora do horário comercial não conseguem marcar consulta imediatamente e podem migrar para clínicas com agenda online. *Verificação:* ausência de widgets/links de plataformas de saúde e de formulário `/agend*`.
- **Falta de lista de convênios ou especialidades no site:** *Hipótese:* pacientes precisam ligar apenas para saber se o plano de saúde é aceito, sobrecarregando a recepção. *Verificação:* ausência de rotas/seções `/convenios` e `/especialidades`.
- **Site sem HTTPS ou sem política de privacidade (LGPD):** *Hipótese:* em serviços de saúde (dados sensíveis), a falta de HTTPS ou aviso de privacidade reduz a confiança do paciente e indica defasagem técnica. *Verificação:* ausência de TLS válido ou de link `/privacidade` / `/lgpd`.
- **Clínica de exames sem link para resultados online:** *Hipótese:* pacientes precisam retornar presencialmente para retirar laudos. *Verificação:* em CNAE `8630502`, ausência de links `/resultados` ou `/exames`.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (Doctoralia, SciELO, Sebrae):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`MedicalClinic`):** https://schema.org/MedicalClinic (URL canônica de especificação; não aberta diretamente neste ambiente — `não testado`).
- **Domínios de plataformas de agendamento/laudos listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

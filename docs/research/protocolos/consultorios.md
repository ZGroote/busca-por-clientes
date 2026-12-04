# Protocolo de Segmento — `consultorios` (Consultórios Médicos, Odontológicos e Terapias)

Alinhado a `config/segmentos.toml` (`consultorios`: CNAEs `8630503`, `8630504`, `8650001`–`8650006` — medicina, odontologia, enfermagem, nutrição, psicologia, fisioterapia, terapia ocupacional, fonoaudiologia).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **Google Business Profile** | Crítico | Descoberta local por especialidade ("dentista", "psicólogo", "fisioterapeuta" + bairro/cidade), avaliações e rota |
| **WhatsApp Business** | Crítico | Principal canal de agendamento, envio de orientações pré-consulta e confirmação para consultórios de menor porte |
| **Plataforma de agendamento / diretório** | Alto | Visibilidade orgânica e marcação online 24/7 (ex.: Doctoralia, BoaConsulta, Zenklub/Psicologia Viva para psicologia, Clinicorp/Simples Dental para odontologia) |
| **Site próprio** | Alto | Apresentação do profissional (registro de conselho CRM/CRO/CRP/CREFITO/CRN), abordagem, localização e agendamento |
| **Instagram** | Médio | Conteúdo informativo e autoridade profissional |
| **Marketplace / Delivery** | Não aplicável | Não se aplica a consultas presenciais ou teleatendimento |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Agendamento online** direto ou via plataforma especializada em saúde.
2. **Contato rápido via WhatsApp** e telefone clicável (`tel:`) visíveis na primeira dobra.
3. **Informações claras de atendimento**: especialidade/serviços, endereço com mapa, convênios ou indicação de atendimento particular/reembolso e opção de teleconsulta (quando aplicável).
4. **Base técnica confiável**: HTTPS, layout mobile responsivo, aviso de privacidade (LGPD) e dados estruturados (`Physician`, `Dentist`, `MedicalBusiness`).

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Agendamento em saúde (terceiros)** | `href`, `iframe[src]` ou `script[src]` contendo: `doctoralia.com.br`, `widget.doctoralia.com.br`, `boaconsulta.com`, `agendamento.iclinic.com.br`, `feegowclinic.com.br`, `clinicorp.com`, `simplesdental.com`, `calendly.com`, `cal.com`, `zenklub.com.br`, `psicologiaviva.com.br` |
| **Agendamento próprio** | `<form>` ou `<a href>` com `/agend`, `/consulta`, `/contato`, `/marcar` |
| **WhatsApp e telefone** | `a[href]` com `wa.me/`, `api.whatsapp.com/send` e `tel:` |
| **Instagram** | `a[href]` contendo `instagram.com/` |
| **Dados estruturados** | `<script type="application/ld+json">` com `"@type": "Physician"`, `"Dentist"`, `"MedicalBusiness"` ou `"LocalBusiness"` |
| **LGPD / Privacidade** | `a[href]` contendo `/privacidade`, `/politica-de-privacidade`, `/lgpd` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, HTTP 200 |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Consultório sem site próprio (ou site fora do ar):** *Hipótese:* pacientes que pesquisam o nome do profissional ou especialidade no Google não encontram página institucional com endereço, formação e forma de agendamento. *Verificação:* ausência de domínio ativo ou resposta HTTP 4xx/5xx.
- **Ausência de agendamento online e de botão de WhatsApp:** *Hipótese:* depender exclusivamente de ligação telefônica cria barreira para pacientes que preferem marcar por mensagem ou fora do horário comercial. *Verificação:* ausência de widgets de agendamento e de links `wa.me`/`api.whatsapp.com`.
- **Site não adaptado para celular ou sem HTTPS:** *Hipótese:* compromete a legibilidade e a percepção de profissionalismo em buscas mobile. *Verificação:* ausência de `meta[name="viewport"]` ou certificado TLS inválido.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (Doctoralia, Sebrae):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`Physician` / `Dentist`):** https://schema.org/Physician e https://schema.org/Dentist (URLs canônicas de especificação; não abertas diretamente neste ambiente — `não testado`).
- **Domínios de plataformas de agendamento listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

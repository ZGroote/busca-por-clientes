# Protocolo de Segmento — `academias` (Academias e Estúdios de Condicionamento Físico)

Alinhado a `config/segmentos.toml` (`academias`: CNAE `9313100` — Atividades de condicionamento físico).  
Data de acesso: **2026-12-03**. Pesquisa baseada exclusivamente em fontes públicas de referência (sem dados de empresas).  
**Lido × testado:** Nenhum domínio de plataforma ou página específica foi aberto/testado diretamente via HTTP neste ambiente; os sinais técnicos listados são padrões de referência a serem validados pela F3-01 apenas quando casarem no HTML. A importância dos canais e funcionalidades abaixo está marcada como **hipótese, sem fonte específica aberta** onde não há URL exata lida diretamente.

---

## 1. Canais digitais que importam

| Canal | Importância (hipótese, sem fonte específica aberta) | Papel no segmento |
|---|---|---|
| **Site próprio** | Crítico | Apresentação de planos/mensalidades, modalidades, grade de horários, fotos da estrutura e matrícula online |
| **Google Business Profile** | Crítico | Descoberta por proximidade ("academia perto de mim"), avaliações, horário de funcionamento e rota |
| **Instagram** | Crítico | Prova social, ambiente, modalidades (musculação, funcional, pilates, lutas) e campanhas de matrícula |
| **WhatsApp Business** | Crítico | Agendamento de aula experimental/visita e esclarecimento de planos |
| **Redes corporativas (agregadores)** | Alto | Captação recorrente de alunos corporativos via Wellhub (antigo Gympass) e TotalPass |
| **App próprio / sistema de gestão** | Alto | Portal de matrícula online, check-in, agendamento de aulas coletivas e ficha de treino (ex.: Tecnofit, EVO/W12, Pacto, Next Fit) |
| **Marketplace / Delivery** | Baixo / Não aplicável | Não se aplica ao serviço principal |

---

## 2. Funcionalidades que indicam maturidade digital

1. **Matrícula online / venda de planos recorrentes** direto pelo site ou portal integrado (EVO, Tecnofit, Pacto, Next Fit).
2. **Agendamento de aula experimental / visita** via formulário ou widget.
3. **Grade de horários e modalidades** publicada e legível em celular.
4. **Indicação de aceitação de benefícios corporativos** (Wellhub/Gympass, TotalPass).
5. **Contato direto via WhatsApp** e estrutura web saudável (HTTPS, mobile responsivo, JSON-LD `ExerciseGym` / `HealthClub`).

---

## 3. Sinais observáveis no site (detectáveis pela F3-01)

| Item | Padrão técnico concreto (HTML / DOM / rede passiva) |
|---|---|
| **Sistemas de gestão / matrícula online** | `href`, `iframe[src]` ou `script[src]` contendo: `tecnofit.com.br`, `tecnofit-site.com.br`, `evow12.com.br`, `evo-totem`, `w12app.com.br`, `pactosolucoes.com.br`, `app.pactosolucoes.com.br`, `nextfit.com.br`, `venda.nextfit.com.br`, `scaonline.com.br`, `zenplanner.com` |
| **Matrícula / aula experimental própria** | `<form>` ou `<a href>` com `/matricula`, `/matricule-se`, `/planos`, `/aula-experimental`, `/experimental`, `/horarios`, `/grade` |
| **Redes corporativas** | Menção em texto/imagem (`alt`/`src`) ou `href` contendo `wellhub.com`, `gympass.com`, `totalpass.com` |
| **WhatsApp** | `a[href]` com `wa.me/`, `api.whatsapp.com/send`, `web.whatsapp.com` |
| **Instagram** | `a[href]` contendo `instagram.com/` |
| **Dados estruturados locais** | `<script type="application/ld+json">` com `"@type": "ExerciseGym"`, `"HealthClub"` ou `"SportsActivityLocation"` |
| **Base técnica mínima** | Esquema `https://`, `<meta name="viewport">`, HTTP 200 |
| **Taxa exata de adoção local em São Carlos** | `não localizado` em fonte pública |

---

## 4. Lacunas que viram oportunidades (hipóteses verificáveis — §10 do brief)

- **Ausência de matrícula online ou agendamento de aula experimental:** *Hipótese:* interessados que pesquisam planos fora do horário comercial não conseguem se matricular nem reservar visita imediatamente. *Verificação:* ausência de domínios de gestão fitness e de formulários `/matricula` ou `/experimental`.
- **Planos, modalidades ou grade de horários não divulgados no site:** *Hipótese:* o aluno em potencial precisa ir presencialmente ou perguntar via mensagem para saber o que a academia oferece, elevando o atrito de conversão. *Verificação:* ausência de rotas/seções `/planos`, `/modalidades`, `/horarios`.
- **Site fora do ar, sem HTTPS ou sem suporte mobile:** *Hipótese:* prejudica a descoberta local e a credibilidade frente a redes concorrentes. *Verificação:* HTTP 4xx/5xx, ausência de TLS válido ou de `meta[name="viewport"]`.

---

## 5. Fontes públicas (acesso: 2026-12-03)

- **Estudos/artigos específicos de mercado (ACAD Brasil, Sebrae, Tecnofit):** `não localizado` — página específica não aberta diretamente neste ambiente; links de página inicial removidos conforme revisão. A classificação de importância dos canais e funcionalidades permanece como **hipótese, sem fonte específica aberta**.
- **Schema.org (`ExerciseGym`):** https://schema.org/ExerciseGym (URL canônica de especificação; não aberta diretamente neste ambiente — `não testado`).
- **Domínios de plataformas fitness/agregadores listados na seção 3:** `não testado` (a F3-01 só afirma o que casar efetivamente no HTML).

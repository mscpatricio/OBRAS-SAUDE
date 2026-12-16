# Autuam — Especificação Técnica e Guia de Desenvolvimento (v2)

**Orquestrador de Cuidado Compartilhado Família–Clínica–Escola (TEA) com Diário Inteligente de Gatilhos**

> **Instrução para o Claude (Claude Code):** este documento é a fonte única de verdade do MVP. Siga a arquitetura, as regras de segurança clínica, a LGPD e as convenções abaixo. Onde houver conflito entre este documento e uma suposição sua, pare e pergunte. Não invente requisitos clínicos ou jurídicos.

**Versão:** 2.0 — dezembro/2026
**Responsável:** Prof. Dr. Patrício Almeida
**Mudanças em relação à v1:** ver Anexo A (registro de revisão).

---

## 1. Visão geral do produto

### 1.1. O problema

Crianças no Transtorno do Espectro Autista (TEA) são acompanhadas por equipes multidisciplinares (fonoaudiologia, terapia ocupacional, psicologia/ABA, neuropediatria), além da escola e da família. Hoje esses agentes atuam em silos:

- A família vira "mensageira" de informações fragmentadas.
- Terapeutas perdem horas semanais redigindo evoluções e relatórios para operadoras de saúde.
- Gatilhos de crises (*meltdowns*/*shutdowns*) em casa ou na escola raramente são cruzados de forma sistemática com o plano terapêutico.

### 1.2. A solução

Plataforma SaaS B2B2C, vendida a clínicas multidisciplinares de TEA, que:

1. **Captura dados sem fricção (áudio primeiro):** pais, terapeutas e professores enviam áudios curtos (15 s a 2 min) ou textos rápidos.
2. **Estrutura com IA:** transcreve, extrai entidades (antecedente, comportamento, consequência, sono, alimentação) e organiza numa linha do tempo única.
3. **Detecta padrões e divergências:** o **código** calcula as correlações; a IA apenas redige a explicação. Divergências de manejo entre ambientes viram alertas para a equipe.
4. **Gera entregáveis com revisão humana:** evolução clínica, resumo para pais, recomendações para o PEI e relatório para convênio — nada sai sem aprovação de um profissional.

### 1.3. Fora do escopo do MVP

Faturamento/cobrança de clínicas, integração TISS com operadoras, assinatura digital ICP-Brasil, aplicativo nativo (o MVP é PWA), busca semântica (pgvector), chat em tempo real.

---

## 2. Perfis, organizações e controle de acesso (RBAC)

### 2.1. Organizações

- **Clínica (`Clinic`)** é o *tenant*. Todo dado clínico pertence a uma clínica.
- **Escola não é tenant.** O professor acessa um paciente por **convite** emitido pela clínica, condicionado ao consentimento `SCHOOL_SHARING` do responsável.
- Um mesmo usuário (ex.: responsável com dois filhos em clínicas diferentes, ou professor com vários alunos) pode ter **vínculo com mais de uma clínica** — por isso o vínculo é uma tabela (`Membership`), e não um campo `clinicId` no usuário.

### 2.2. Papéis

| Papel | Pode | Não pode |
| :--- | :--- | :--- |
| `CLINIC_ADMIN` | Gerir a clínica, profissionais, pacientes, vínculos e convites; ver a auditoria. | Ler conteúdo clínico de pacientes, salvo se também tiver vínculo terapêutico; alterar registros aprovados por terceiros. |
| `THERAPIST` | Ver e registrar apenas nos pacientes da sua equipe de cuidado (`CareTeamMember`); ver o diário da família e da escola; revisar, editar e aprovar rascunhos da IA. | Acessar pacientes sem vínculo. |
| `PARENT` | Registrar no diário; ver resumos aprovados e liberados; conceder e revogar consentimentos; pedir exportação dos dados. | Ver notas técnicas internas (`visibility = CLINIC_ONLY`). |
| `TEACHER` | Registrar ocorrências escolares do aluno vinculado; ver as orientações do PEI aprovadas e liberadas. | Ver laudos, prontuário, diário da família ou notas clínicas. |

### 2.3. Regras de acesso (aplicar em toda consulta)

1. **Isolamento de tenant:** toda consulta filtra por `clinicId` vindo da **sessão**, nunca do corpo da requisição.
2. **Vínculo com o paciente:** além do tenant, exigir vínculo explícito — `CareTeamMember` (terapeuta), `Guardianship` (responsável) ou `SchoolAccess` ativo (professor).
3. **Visibilidade do registro:** `TimelineEntry.visibility` ∈ {`CLINIC_ONLY`, `FAMILY`, `SCHOOL`}; o papel define o que pode ser lido.
4. **Defesa em profundidade:** além da checagem na aplicação, ativar *Row Level Security* (RLS) no PostgreSQL para as tabelas clínicas.
5. **Toda leitura de dado clínico gera `AuditLog`.**

### 2.4. Autenticação

- Supabase Auth (e-mail + link mágico ou senha) com **MFA obrigatório** para `CLINIC_ADMIN` e `THERAPIST`.
- Convites com token de uso único, validade de 72 h.
- Sessão expira após 30 min de inatividade em dispositivos de profissionais.

---

## 3. Escopo funcional do MVP

### Módulo A — Captura áudio-primeiro e Diário de Gatilhos

- Gravador no navegador (`MediaRecorder`), com prévia, regravação e envio. Atenção: o Safari/iOS grava em `audio/mp4`; o Chrome, em `audio/webm`. Aceitar os dois.
- Envio direto ao *storage* privado por URL assinada de curta duração (≤ 5 min).
- **Fila offline:** se a conexão cair (comum na Região Norte), guardar o áudio no IndexedDB e reenviar depois.
- Entrada alternativa por texto livre ou formulário rápido (intensidade 1–5, duração, local).
- O autor informa **quando** aconteceu (`occurredAt`); o padrão é "agora", no fuso do usuário.
- Categorias (enum único em todo o sistema): `THERAPY_SESSION`, `DYSREGULATION_CRISIS`, `SLEEP_FEEDING_ROUTINE`, `SCHOOL_EVENT`, `OTHER`.

### Módulo B — Pipeline de IA

Estados do registro (`EntryStatus`): `UPLOADED → TRANSCRIBING → EXTRACTING → NEEDS_REVIEW → DONE`, ou `FAILED` (com motivo e botão de reprocessar).

1. **Portão de consentimento:** antes de qualquer chamada externa, verificar `ConsentRecord` ativo de escopo `AI_PROCESSING`. Sem consentimento, o registro é salvo, mas **não** é processado (fica `AWAITING_CONSENT`).
2. **Transcrição (STT):** provedor configurável por variável de ambiente (OpenAI ou Deepgram, `pt-BR`), com vocabulário de apoio (ABA, TEA, PEI, CAA, estereotipia, ecolalia, *meltdown*, *shutdown*).
3. **Anonimização do texto:** substituir nomes, CPF, endereço, telefone, nome da escola e de terceiros por marcadores (`[CRIANCA]`, `[PESSOA_1]`, `[ESCOLA]`). O mapa de substituição fica **só no nosso banco**, criptografado.
   - **Limite conhecido:** o áudio enviado ao STT contém voz e nomes falados e não pode ser anonimizado. Isso precisa constar do termo de consentimento e do contrato com o provedor.
4. **Extração estruturada:** Claude API com saída por ferramenta (*tool use*) e validação Zod (seção 6.3). Cada campo extraído traz o **trecho literal** que o justifica (`evidence`). Campo sem evidência = `null`, nunca inventado.
5. **Sinais de risco (sempre para humano):** autolesão, agressão com ferimento, ingestão de objeto/substância, fuga, sinais de violência ou negligência. Geram `RiskAlert` imediato para a equipe; a IA **não** classifica nem conclui — só sinaliza o trecho. (Suspeita de maus-tratos tem notificação obrigatória pelo ECA; a decisão é do profissional.)
6. **Revisão:** registros de terapeuta passam por `NEEDS_REVIEW`; registros de pais e escola ficam visíveis à equipe já com a marca "extraído por IA — não revisado".

### Módulo C — Padrões e divergências

- Janela padrão de **14 dias** (configurável entre 7 e 30) por paciente; job semanal e sob demanda.
- **Cálculo determinístico em código** (SQL/TypeScript), nunca pelo modelo:
  - frequência de crises por ambiente, faixa de horário e dia da semana;
  - crises após noite com sono < limite (padrão 6 h) vs. demais noites;
  - gatilhos mais citados antes de crises;
  - taxa de "estratégia eficaz" por estratégia.
- **Regra de amostra mínima:** só exibir correlação com pelo menos 5 eventos na janela; abaixo disso, mostrar "dados insuficientes".
- A IA recebe os números já calculados e redige 2–4 frases em linguagem probabilística ("os registros sugerem…"), sem nomes.
- **Divergência de manejo:** compara as estratégias usadas em casa/escola com as orientações vigentes do plano (`CarePlanGuideline`). O modelo aponta a possível divergência e cita os dois trechos; o terapeuta confirma ou descarta.

### Módulo D — Entregáveis com revisão humana

- Tipos (`ReportType`): `CLINICAL_NOTE` (SOAP ou ABA), `PARENT_SUMMARY`, `SCHOOL_PEI_GUIDANCE`, `HEALTH_PLAN_REPORT`.
- Fluxo: `DRAFT_AI → IN_REVIEW → APPROVED → SHARED` (ou `REJECTED`).
- **Regra de ouro:** nenhum documento gerado por IA chega a pais, escola ou convênio sem aprovação explícita de profissional vinculado ao paciente. O botão "Aprovar" exige confirmação e registra quem, quando e o *hash* do conteúdo.
- Documento aprovado é **imutável**. Correção = nova versão ou adendo, com a anterior preservada.
- Toda peça gerada traz rodapé: "Rascunho elaborado com apoio de IA e revisado por [profissional, registro no conselho]".
- Exportação em PDF.

---

## 4. Arquitetura técnica

### 4.1. Stack (decisões fechadas para o MVP)

| Camada | Escolha |
| :--- | :--- |
| Fullstack | Next.js (App Router, versão estável atual), React, TypeScript `strict` |
| UI | Tailwind CSS + shadcn/ui + Lucide; WCAG 2.1 AA; paleta calma, sem animações intensas |
| Banco | PostgreSQL no Supabase (região São Paulo), com RLS |
| ORM | Prisma |
| Auth | Supabase Auth com MFA |
| Storage | Supabase Storage, bucket privado, URLs assinadas curtas |
| Filas | Trigger.dev (ou Upstash QStash) — o processamento de IA nunca roda na requisição do usuário |
| STT | Provedor plugável (`STT_PROVIDER=openai|deepgram`), `pt-BR` |
| LLM | Anthropic Claude API, modelo por variável de ambiente (`ANTHROPIC_MODEL`, padrão `claude-sonnet-5-5`), saída por *tool use* + Zod |
| Testes | Vitest (unidade) + Playwright (fluxos críticos) |

### 4.2. Estrutura de pastas

```text
src/
├── app/
│   ├── (auth)/                 # login, MFA, convites
│   ├── (dashboard)/
│   │   ├── clinic/             # equipe, pacientes, convites, auditoria
│   │   ├── patients/[id]/      # linha do tempo, alertas, relatórios
│   │   ├── review/             # fila de revisão do terapeuta
│   │   └── diary/              # tela simples áudio-primeiro (pais/escola)
│   ├── consent/                # termo de consentimento e revogação
│   └── api/
│       ├── audio/              # URL assinada de upload
│       ├── jobs/               # disparo de jobs
│       └── webhooks/           # retorno da fila (assinatura verificada)
├── components/
│   ├── ui/
│   ├── audio-recorder/
│   └── timeline/
├── lib/
│   ├── ai/
│   │   ├── prompts/            # prompts versionados (v1, v2…) com testes
│   │   ├── schemas/            # Zod
│   │   ├── stt/                # adaptadores de transcrição
│   │   └── client.ts           # wrapper com retry, timeout e log sem PII
│   ├── analytics/              # cálculos determinísticos de padrões
│   ├── auth/                   # sessão, RBAC, guardas de acesso
│   ├── consent/                # portão de consentimento
│   ├── db/                     # Prisma + helpers com escopo de tenant
│   └── security/               # criptografia de campo, anonimização, auditoria
├── jobs/                       # transcribe, extract, analyze-patterns, generate-report
└── middleware.ts
```

---

## 5. Modelo de dados (Prisma)

```prisma
enum Role { CLINIC_ADMIN THERAPIST PARENT TEACHER }

enum EntrySource { THERAPY_SESSION HOME_DIARY SCHOOL_LOG }

enum EntryCategory {
  THERAPY_SESSION
  DYSREGULATION_CRISIS
  SLEEP_FEEDING_ROUTINE
  SCHOOL_EVENT
  OTHER
}

enum EntryStatus {
  UPLOADED
  AWAITING_CONSENT
  TRANSCRIBING
  EXTRACTING
  NEEDS_REVIEW
  DONE
  FAILED
}

enum Visibility { CLINIC_ONLY FAMILY SCHOOL }

enum ReportType { CLINICAL_NOTE PARENT_SUMMARY SCHOOL_PEI_GUIDANCE HEALTH_PLAN_REPORT }

enum ReportStatus { DRAFT_AI IN_REVIEW APPROVED SHARED REJECTED }

enum ConsentScope { AI_PROCESSING SCHOOL_SHARING AUDIO_RETENTION }

enum AlertType { RISK_SIGNAL PATTERN MANAGEMENT_DIVERGENCE }

enum AlertStatus { OPEN ACKNOWLEDGED DISMISSED RESOLVED }

model Clinic {
  id          String       @id @default(cuid())
  name        String
  cnpj        String?      @unique
  memberships Membership[]
  patients    Patient[]
  createdAt   DateTime     @default(now())
}

model User {
  id               String       @id                 // = id do Supabase Auth
  email            String       @unique
  name             String
  professionalReg  String?      // ex.: "CRP 10/12345", "CREFITO", "CRFa"
  memberships      Membership[]
  createdAt        DateTime     @default(now())
}

model Membership {
  id        String   @id @default(cuid())
  userId    String
  user      User     @relation(fields: [userId], references: [id])
  clinicId  String
  clinic    Clinic   @relation(fields: [clinicId], references: [id])
  role      Role
  active    Boolean  @default(true)
  createdAt DateTime @default(now())

  @@unique([userId, clinicId, role])
  @@index([clinicId])
}

model Patient {
  id             String          @id @default(cuid())
  clinicId       String
  clinic         Clinic          @relation(fields: [clinicId], references: [id])
  fullNameEnc    String          // criptografado no nível de campo
  displayName    String          // apelido/primeiro nome para a UI
  birthDate      DateTime
  supportLevel   Int?            // 1, 2 ou 3 (DSM-5-TR)
  sensoryProfile Json?
  careTeam       CareTeamMember[]
  guardians      Guardianship[]
  schoolAccess   SchoolAccess[]
  guidelines     CarePlanGuideline[]
  entries        TimelineEntry[]
  reports        Report[]
  consents       ConsentRecord[]
  alerts         Alert[]
  createdAt      DateTime        @default(now())

  @@index([clinicId])
}

model CareTeamMember {
  id        String   @id @default(cuid())
  patientId String
  patient   Patient  @relation(fields: [patientId], references: [id])
  userId    String
  specialty String   // "FONO", "TO", "PSICOLOGIA_ABA", "NEUROPEDIATRIA"...
  active    Boolean  @default(true)
  @@unique([patientId, userId])
}

model Guardianship {
  id           String  @id @default(cuid())
  patientId    String
  patient      Patient @relation(fields: [patientId], references: [id])
  userId       String
  relationship String  // "MAE", "PAI", "RESPONSAVEL_LEGAL"
  isLegalGuardian Boolean @default(true)
  @@unique([patientId, userId])
}

model SchoolAccess {
  id         String    @id @default(cuid())
  patientId  String
  patient    Patient   @relation(fields: [patientId], references: [id])
  userId     String    // professor
  schoolName String
  grantedById String   // responsável que autorizou
  expiresAt  DateTime? // fim do ano letivo
  revokedAt  DateTime?
  @@unique([patientId, userId])
}

model CarePlanGuideline {
  id          String   @id @default(cuid())
  patientId   String
  patient     Patient  @relation(fields: [patientId], references: [id])
  authorId    String
  text        String   @db.Text   // ex.: "Em crise, reduzir estímulos e oferecer abafador"
  context     String   // "CASA", "ESCOLA", "TODOS"
  active      Boolean  @default(true)
  createdAt   DateTime @default(now())
}

model TimelineEntry {
  id              String        @id @default(cuid())
  clinicId        String        // redundante de propósito, para RLS
  patientId       String
  patient         Patient       @relation(fields: [patientId], references: [id])
  authorId        String
  source          EntrySource
  category        EntryCategory?
  status          EntryStatus   @default(UPLOADED)
  visibility      Visibility    @default(CLINIC_ONLY)
  audioPath       String?       // caminho no bucket privado (não URL)
  transcriptEnc   String?       @db.Text  // criptografado
  structuredData  Json?         // saída validada pelo Zod
  promptVersion   String?
  modelId         String?
  reviewedById    String?
  reviewedAt      DateTime?
  failureReason   String?
  occurredAt      DateTime
  createdAt       DateTime      @default(now())

  @@index([patientId, occurredAt])
  @@index([clinicId])
}

model Report {
  id           String       @id @default(cuid())
  clinicId     String
  patientId    String
  patient      Patient      @relation(fields: [patientId], references: [id])
  type         ReportType
  version      Int          @default(1)
  previousId   String?      // versão anterior (correções)
  contentMd    String       @db.Text
  contentHash  String?      // gravado na aprovação
  status       ReportStatus @default(DRAFT_AI)
  periodStart  DateTime
  periodEnd    DateTime
  approvedById String?
  approvedAt   DateTime?
  sharedAt     DateTime?
  createdAt    DateTime     @default(now())
}

model ConsentRecord {
  id           String       @id @default(cuid())
  patientId    String
  patient      Patient      @relation(fields: [patientId], references: [id])
  guardianId   String       // User com Guardianship legal
  scope        ConsentScope
  termVersion  String       // versão do texto aceito
  termHash     String       // hash do texto exibido
  granted      Boolean
  ipAddress    String
  userAgent    String
  recordedAt   DateTime     @default(now())
  revokedAt    DateTime?

  @@index([patientId, scope])
}

model Alert {
  id          String      @id @default(cuid())
  clinicId    String
  patientId   String
  patient     Patient     @relation(fields: [patientId], references: [id])
  type        AlertType
  status      AlertStatus @default(OPEN)
  summary     String      @db.Text
  evidence    Json        // ids dos registros e trechos
  metrics     Json?       // números calculados em código
  handledById String?
  handledAt   DateTime?
  createdAt   DateTime    @default(now())
}

model PiiMap {
  id        String   @id @default(cuid())
  entryId   String   @unique
  mapEnc    String   @db.Text   // { "[PESSOA_1]": "Ana" } criptografado
  createdAt DateTime @default(now())
}

model AuditLog {
  id         String   @id @default(cuid())
  clinicId   String?
  userId     String
  action     String   // VIEW_PATIENT, VIEW_ENTRY, APPROVE_REPORT, EXPORT_DATA, GRANT_CONSENT, REVOKE_CONSENT...
  resourceType String
  resourceId String
  ipAddress  String?
  userAgent  String?
  metadata   Json?    // nunca conteúdo clínico
  createdAt  DateTime @default(now())

  @@index([clinicId, createdAt])
}
```

**Regras do banco:**

- `AuditLog` é somente inserção: revogar `UPDATE` e `DELETE` do papel da aplicação.
- `Report` com `status = APPROVED` ou `SHARED` não aceita `UPDATE` de `contentMd` (trigger no banco).
- Campos `*Enc` usam criptografia simétrica (AES-256-GCM) com chave fora do banco (variável de ambiente/KMS).

---

## 6. Engenharia de prompts e segurança clínica

### 6.1. Proibições

1. A IA **nunca** diagnostica, sugere medicação ou dose, nem emite juízo clínico definitivo.
2. Linguagem sempre probabilística e de apoio à decisão ("os registros sugerem uma possível relação…; recomenda-se avaliação da equipe").
3. Nada de inferir o que não foi dito. Sem evidência no texto, o campo vai `null`.
4. Resumos para pais: linguagem empática, sem culpabilizar a família, sem jargão; termos técnicos inevitáveis vêm explicados.
5. Orientações para a escola: práticas e observáveis, sem dados de saúde além do estritamente necessário.

### 6.2. Prompts versionados

- Cada prompt é um arquivo em `src/lib/ai/prompts/` com versão (`extract-entry.v1.ts`).
- Cada registro guarda `promptVersion` e `modelId`.
- Conjunto de 20 transcrições fictícias (sem dados reais) como teste de regressão dos prompts.

### 6.3. Schema de extração (Zod)

```typescript
const Evidence = z.object({
  value: z.string(),
  quote: z.string().describe("Trecho literal da transcrição que sustenta o valor"),
});

export const ExtractedEntrySchema = z.object({
  summary: z.string().max(400),
  category: z.enum([
    "THERAPY_SESSION",
    "DYSREGULATION_CRISIS",
    "SLEEP_FEEDING_ROUTINE",
    "SCHOOL_EVENT",
    "OTHER",
  ]),
  antecedents: z.array(Evidence).describe("Gatilhos sensoriais, ambientais ou de rotina"),
  behaviors: z.array(Evidence).describe("Comportamentos observáveis, sem interpretação"),
  interventions: z.array(Evidence).describe("Estratégias usadas para regular ou ensinar"),
  interventionOutcome: z.enum(["EFFECTIVE", "PARTIAL", "NOT_EFFECTIVE", "NOT_REPORTED"]),
  intensity: z.number().int().min(1).max(5).nullable(),
  durationMinutes: z.number().int().positive().nullable(),
  sleepHoursPreviousNight: z.number().min(0).max(24).nullable(),
  feedingNotes: z.string().nullable(),
  therapyGoalsWorked: z.array(Evidence).describe("Só para registros de terapeuta"),
  riskSignals: z.array(Evidence).describe("Autolesão, agressão com ferimento, ingestão, fuga, sinais de violência ou negligência"),
});
```

A divergência de manejo **não** fica neste schema: é calculada em etapa separada, comparando `interventions` com `CarePlanGuideline` ativas.

---

## 7. LGPD e conformidade (dados sensíveis de crianças)

Base: dados de saúde são sensíveis (LGPD, art. 11) e o tratamento de dados de crianças deve atender ao seu melhor interesse (art. 14). A clínica é a **controladora**; o Autuam é **operador**.

1. **Consentimento específico e em destaque**, dado por responsável legal, por escopo: `AI_PROCESSING`, `SCHOOL_SHARING`, `AUDIO_RETENTION`. Guardar versão e *hash* do texto aceito. Revogação a qualquer momento, com efeito imediato no pipeline.
2. **Termo em linguagem simples**, informando: quais provedores recebem o áudio/texto, que o áudio não pode ser anonimizado, que há transferência internacional, por quanto tempo os dados ficam guardados e como revogar.
3. **Transferência internacional:** os provedores de IA processam fora do Brasil. Usar mecanismo válido (cláusulas-padrão contratuais da ANPD — Resolução CD/ANPD nº 19/2024) e contratar os provedores sob termos comerciais que vedem uso para treinamento, com retenção zero quando o provedor oferecer.
4. **Minimização:** só o texto anonimizado vai ao LLM; o áudio vai apenas ao STT; logs da aplicação nunca contêm conteúdo clínico.
5. **Retenção do áudio:** apagar o arquivo de áudio 30 dias após a transcrição ser revisada, salvo consentimento `AUDIO_RETENTION`.
6. **Guarda do prontuário:** registros que compõem prontuário seguem o prazo mínimo de 20 anos a partir do último registro (Lei nº 13.787/2018). Pedido de exclusão anonimiza o que não for prontuário e mantém o que a lei obriga, informando o titular.
7. **Direitos do titular:** exportação completa em JSON e PDF; registro de cada pedido e da resposta.
8. **Auditoria:** toda leitura de prontuário, geração, aprovação, compartilhamento e exportação.
9. **Incidentes:** procedimento escrito de resposta e comunicação à ANPD e aos titulares.
10. **Documentos de apoio a produzir antes do piloto:** RIPD (relatório de impacto), contrato de operador com a clínica, política de privacidade e termos de uso — com revisão jurídica.
11. **Conselhos profissionais:** cada profissão (CRP, COFFITO, CRFa, CRM) tem regras próprias de prontuário e registro eletrônico. No MVP, a "assinatura" é aprovação com trilha de auditoria; validar com os conselhos antes de tratar a evolução como prontuário oficial.

---

## 8. Roteiro de desenvolvimento (sprints)

Cada sprint só começa com os critérios de aceite do anterior cumpridos e os testes passando.

**Sprint 0 — Preparação (1–2 dias)**
Repositório, CI (lint, typecheck, testes), projeto Supabase em São Paulo, variáveis de ambiente, `README`, dados fictícios (*seed*) com 1 clínica, 2 terapeutas, 2 responsáveis, 1 professor, 2 pacientes.

**Sprint 1 — Fundação e segurança**
Auth com MFA, `Membership`, guardas de RBAC, RLS, `AuditLog` somente inserção, criptografia de campo, CRUD de pacientes, vínculos (equipe, responsáveis, escola por convite) e tela de consentimento com revogação.
*Aceite:* teste automatizado prova que usuário da clínica A não lê nada da clínica B; professor não lê registro `CLINIC_ONLY`; sem consentimento, o pipeline não roda.

**Sprint 2 — Captura e linha do tempo**
`AudioRecorder` (webm e mp4, fila offline), upload assinado, jobs de transcrição e extração, anonimização, validação Zod, sinais de risco, fila de revisão, linha do tempo filtrável por origem, categoria e período.
*Aceite:* áudio gravado no celular vira registro estruturado em até 2 min; falha do provedor vira `FAILED` com reprocessamento.

**Sprint 3 — Padrões e divergências**
Cálculos determinísticos em `lib/analytics`, regra de amostra mínima, narrativa da IA sobre números prontos, cadastro de orientações do plano, detecção de divergências, painel de alertas.
*Aceite:* com o *seed*, o painel mostra a correlação sono × crise com os números corretos (conferidos por teste).

**Sprint 4 — Entregáveis com revisão humana**
Geração dos quatro tipos de rascunho, editor Markdown, aprovação com *hash*, imutabilidade, versões, liberação para pais/escola, PDF, exportação dos dados do paciente.
*Aceite:* não existe caminho no sistema para pais ou escola verem um relatório que não esteja `APPROVED`.

---

## 9. Convenções de código

- **Idioma:** código, tabelas, variáveis e comentários técnicos em inglês; interface, mensagens ao usuário e textos gerados pela IA em português do Brasil.
- **TypeScript:** `strict`, sem `any`; toda entrada de Server Action/Route Handler validada com Zod.
- **Acesso a dados:** só por helpers em `lib/db` que exigem `ctx` (usuário, clínica, papel); proibido usar o cliente Prisma direto nas rotas.
- **IDOR:** conferir `clinicId` da sessão **e** o vínculo com o paciente em toda leitura e escrita.
- **Logs:** nunca registrar transcrição, nome ou dado clínico.
- **Testes obrigatórios:** schemas Zod, anonimização, guardas de RBAC, isolamento de tenant, portão de consentimento, imutabilidade de relatórios aprovados, cálculos de padrões.
- **Acessibilidade:** navegação por teclado, contraste AA, botões grandes na tela do diário, sem dependência exclusiva de cor.

---

## Anexo A — Registro de revisão (v1 → v2)

| # | Ponto da v1 | Problema | O que mudou na v2 |
| :-- | :--- | :--- | :--- |
| 1 | Categorias diferentes na seção 3 e no schema Zod | Duas listas incompatíveis quebrariam a validação | Enum único `EntryCategory` |
| 2 | Modelo `claude-3-7-sonnet` | Modelo desatualizado e fixo no código | Modelo por variável de ambiente, padrão `claude-sonnet-5-5` |
| 3 | `User.clinicId` único | Pais e professores podem ter vínculo com mais de uma clínica | Tabela `Membership` |
| 4 | Sem vínculo terapeuta/pais/professor ↔ paciente | O RBAC descrito não tinha como ser aplicado | `CareTeamMember`, `Guardianship`, `SchoolAccess` |
| 5 | Consentimento sem revogação nem versão do termo | Não comprova o que foi aceito nem permite retirar | `revokedAt`, `termVersion`, `termHash`, escopos em enum |
| 6 | `isPrivateToClinic` booleano | Não diferencia família e escola | `visibility` com três níveis |
| 7 | Sem estado do processamento | Falhas de IA ficariam invisíveis | `EntryStatus` com `FAILED` e reprocessamento |
| 8 | `aiConfidence` | Modelos de linguagem não dão confiança calibrada | Evidência literal por campo |
| 9 | Correlações "pela IA" | Risco de número inventado | Cálculo em código; IA só redige; amostra mínima |
| 10 | Janela 7–30 dias × 14 dias | Inconsistência | Padrão 14, configurável 7–30 |
| 11 | Anonimização só do texto | O áudio vai ao STT com nomes e voz | Limite declarado no termo e no contrato |
| 12 | Sem tratamento de sinais de risco | Autolesão ou suspeita de maus-tratos poderiam passar como "registro comum" | `riskSignals` + `Alert` imediato para humano |
| 13 | Relatório editável após aprovação | Fragiliza a trilha clínica | Imutável, com versões e *hash* |
| 14 | `AuditLog` sem proteção | Poderia ser alterado | Somente inserção no banco |
| 15 | pgvector no MVP sem uso no schema | Complexidade sem função definida | Fora do MVP |
| 16 | Sem transferência internacional | Provedores de IA estão fora do Brasil | Item específico com cláusulas-padrão da ANPD |
| 17 | Sem retenção do áudio | Guarda indefinida de dado sensível | Exclusão em 30 dias, salvo consentimento |
| 18 | Sem MFA nem RLS | Proteção só na aplicação | MFA para profissionais e RLS no banco |
| 19 | Sem modo offline | Conexão instável em parte da Região Norte | Fila offline no IndexedDB |
| 20 | Assinatura não definida | Confusão com assinatura digital oficial | Aprovação auditada no MVP; ICP-Brasil e regras dos conselhos na fase 2 |

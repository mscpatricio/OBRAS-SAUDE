/**
 * Fictitious seed. Run through `pnpm db:reset` (or `pnpm db:seed` on an
 * empty database). NEVER put real patient data here.
 */
import "dotenv/config";
import { createHash } from "node:crypto";
import type { Prisma } from "../../src/generated/prisma/client";
import { createPrismaClient } from "../../src/lib/db/client";
import { encryptField, parseEncryptionKey } from "../../src/lib/security/crypto";
import {
  SCHOOL_NAME,
  SEED_DAYS,
  anchorSunday,
  atLocalTime,
  dayPlans,
  ids,
} from "./plan";

const prisma = createPrismaClient(process.env.DATABASE_URL);
const key = parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY);
const enc = (text: string): string => encryptField(text, key);
const sha256 = (text: string): string => createHash("sha256").update(text, "utf8").digest("hex");

const PROMPT_VERSION = "seed";
const MODEL_ID = "seed-fixture";
const CONSENT_TERM_VERSION = "v1-rascunho";
const CONSENT_TERM_PLACEHOLDER =
  "RASCUNHO — revisar com jurídico. Texto do termo de consentimento entra na ETAPA 3.";

type Evidence = { value: string; quote: string };

/** Shape of spec section 6.3 (validated by Zod from ETAPA 5 on). */
interface Extracted {
  summary: string;
  category: "THERAPY_SESSION" | "DYSREGULATION_CRISIS" | "SLEEP_FEEDING_ROUTINE" | "SCHOOL_EVENT" | "OTHER";
  antecedents: Evidence[];
  behaviors: Evidence[];
  interventions: Evidence[];
  interventionOutcome: "EFFECTIVE" | "PARTIAL" | "NOT_EFFECTIVE" | "NOT_REPORTED";
  intensity: number | null;
  durationMinutes: number | null;
  sleepHoursPreviousNight: number | null;
  feedingNotes: string | null;
  therapyGoalsWorked: Evidence[];
  riskSignals: Evidence[];
}

const emptyExtraction = {
  antecedents: [],
  behaviors: [],
  interventions: [],
  interventionOutcome: "NOT_REPORTED",
  intensity: null,
  durationMinutes: null,
  sleepHoursPreviousNight: null,
  feedingNotes: null,
  therapyGoalsWorked: [],
  riskSignals: [],
} satisfies Omit<Extracted, "summary" | "category">;

function asJson(value: Extracted): Prisma.InputJsonValue {
  return value as unknown as Prisma.InputJsonValue;
}

function formatHours(hours: number): string {
  return hours.toLocaleString("pt-BR");
}

const SCHOOL_TRIGGERS = [
  { value: "Barulho alto no recreio", quote: "o sinal do recreio tocou e ficou muito barulho" },
  { value: "Mudança de sala sem aviso", quote: "a aula de hoje mudou de sala sem avisar antes" },
  { value: "Fila do lanche com muita gente", quote: "na fila do lanche estava muito cheio" },
] as const;

async function main(): Promise<void> {
  const anchor = anchorSunday(new Date());
  const { users, patients } = ids;

  await prisma.clinic.create({
    data: { id: ids.clinic, name: "Clínica Fictícia Horizonte" },
  });

  await prisma.user.createMany({
    data: [
      { id: users.admin, email: "admin@horizonte.autuam.test", name: "Ana Administradora" },
      {
        id: users.therapistAba,
        email: "bruno.aba@horizonte.autuam.test",
        name: "Bruno Terapeuta",
        professionalReg: "CRP 00/00001 (fictício)",
      },
      {
        id: users.therapistFono,
        email: "carla.fono@horizonte.autuam.test",
        name: "Carla Fonoaudióloga",
        professionalReg: "CRFa 0-00002 (fictício)",
      },
      { id: users.parentLucas, email: "daniela.mae@familia.autuam.test", name: "Daniela Responsável" },
      { id: users.parentMarina, email: "eduardo.pai@familia.autuam.test", name: "Eduardo Responsável" },
      { id: users.teacher, email: "fernanda.prof@escola.autuam.test", name: "Fernanda Professora" },
    ],
  });

  await prisma.membership.createMany({
    data: [
      { userId: users.admin, clinicId: ids.clinic, role: "CLINIC_ADMIN" },
      { userId: users.therapistAba, clinicId: ids.clinic, role: "THERAPIST" },
      { userId: users.therapistFono, clinicId: ids.clinic, role: "THERAPIST" },
      { userId: users.parentLucas, clinicId: ids.clinic, role: "PARENT" },
      { userId: users.parentMarina, clinicId: ids.clinic, role: "PARENT" },
      { userId: users.teacher, clinicId: ids.clinic, role: "TEACHER" },
    ],
  });

  await prisma.patient.create({
    data: {
      id: patients.lucas,
      clinicId: ids.clinic,
      fullNameEnc: enc("Lucas Exemplo Fictício"),
      displayName: "Lucas",
      birthDate: new Date("2019-04-12T00:00:00Z"),
      supportLevel: 2,
      sensoryProfile: { hyper: ["sons altos", "multidão"], hypo: ["pressão profunda"] },
    },
  });
  await prisma.patient.create({
    data: {
      id: patients.marina,
      clinicId: ids.clinic,
      fullNameEnc: enc("Marina Teste Fictícia"),
      displayName: "Marina",
      birthDate: new Date("2020-09-03T00:00:00Z"),
      supportLevel: 1,
      sensoryProfile: { hyper: ["texturas de roupa"], hypo: [] },
    },
  });

  // Care team: Bruno follows both patients; Carla follows only Lucas
  // (so Carla has NO link to Marina — used by ETAPA 2 isolation tests).
  await prisma.careTeamMember.createMany({
    data: [
      { patientId: patients.lucas, userId: users.therapistAba, specialty: "PSICOLOGIA_ABA" },
      { patientId: patients.lucas, userId: users.therapistFono, specialty: "FONO" },
      { patientId: patients.marina, userId: users.therapistAba, specialty: "PSICOLOGIA_ABA" },
    ],
  });

  await prisma.guardianship.createMany({
    data: [
      { patientId: patients.lucas, userId: users.parentLucas, relationship: "MAE" },
      { patientId: patients.marina, userId: users.parentMarina, relationship: "PAI" },
    ],
  });

  const recordedAt = atLocalTime(anchor, 0, 8);
  const termHash = sha256(CONSENT_TERM_PLACEHOLDER);
  const consent = (patientId: string, guardianId: string, scope: "AI_PROCESSING" | "SCHOOL_SHARING") => ({
    patientId,
    guardianId,
    scope,
    termVersion: CONSENT_TERM_VERSION,
    termHash,
    granted: true,
    ipAddress: "127.0.0.1",
    userAgent: "autuam-seed",
    recordedAt,
  });
  // Lucas: AI + school sharing. Marina: AI only (no school sharing).
  await prisma.consentRecord.createMany({
    data: [
      consent(patients.lucas, users.parentLucas, "AI_PROCESSING"),
      consent(patients.lucas, users.parentLucas, "SCHOOL_SHARING"),
      consent(patients.marina, users.parentMarina, "AI_PROCESSING"),
    ],
  });

  await prisma.schoolAccess.create({
    data: {
      patientId: patients.lucas,
      userId: users.teacher,
      schoolName: SCHOOL_NAME,
      grantedById: users.parentLucas,
      expiresAt: atLocalTime(anchor, SEED_DAYS - 1 + 90, 23, 59),
    },
  });

  await prisma.carePlanGuideline.createMany({
    data: [
      {
        patientId: patients.lucas,
        authorId: users.therapistAba,
        text: "Em crise, reduzir estímulos e oferecer o abafador de ruído.",
        context: "TODOS",
      },
      {
        patientId: patients.lucas,
        authorId: users.therapistAba,
        text: "Antecipar mudanças de rotina com o quadro visual pela manhã.",
        context: "ESCOLA",
      },
    ],
  });

  const entries: Prisma.TimelineEntryCreateManyInput[] = [];
  const base = { clinicId: ids.clinic, promptVersion: PROMPT_VERSION, modelId: MODEL_ID };

  for (const day of dayPlans) {
    // Morning sleep log by the parent (home diary).
    const sleepText = `Ele dormiu umas ${formatHours(day.sleepHoursPreviousNight)} horas essa noite.`;
    entries.push({
      ...base,
      patientId: patients.lucas,
      authorId: users.parentLucas,
      source: "HOME_DIARY",
      category: "SLEEP_FEEDING_ROUTINE",
      status: "DONE",
      visibility: "FAMILY",
      transcriptEnc: enc(sleepText),
      structuredData: asJson({
        ...emptyExtraction,
        summary: `Sono da noite anterior: ${formatHours(day.sleepHoursPreviousNight)} h.`,
        category: "SLEEP_FEEDING_ROUTINE",
        sleepHoursPreviousNight: day.sleepHoursPreviousNight,
      }),
      occurredAt: atLocalTime(anchor, day.index, 7, 30),
    });

    if (day.schoolCrisis) {
      const trigger = SCHOOL_TRIGGERS[day.index % SCHOOL_TRIGGERS.length];
      const effective = day.index % 2 === 0;
      const text =
        `Hoje ${trigger.quote}. O aluno tapou os ouvidos, gritou e se jogou no chão por uns 15 minutos. ` +
        `Levei para o cantinho da calma e ofereci o abafador${effective ? ", e ele se acalmou" : ", ajudou um pouco"}.`;
      entries.push({
        ...base,
        patientId: patients.lucas,
        authorId: users.teacher,
        source: "SCHOOL_LOG",
        category: "DYSREGULATION_CRISIS",
        status: "DONE",
        visibility: "SCHOOL",
        transcriptEnc: enc(text),
        structuredData: asJson({
          ...emptyExtraction,
          summary: "Crise na escola após estímulo sensorial; acolhido no cantinho da calma.",
          category: "DYSREGULATION_CRISIS",
          antecedents: [{ value: trigger.value, quote: trigger.quote }],
          behaviors: [
            { value: "Tapou os ouvidos", quote: "tapou os ouvidos" },
            { value: "Gritou e se jogou no chão", quote: "gritou e se jogou no chão" },
          ],
          interventions: [
            { value: "Cantinho da calma", quote: "Levei para o cantinho da calma" },
            { value: "Abafador de ruído", quote: "ofereci o abafador" },
          ],
          interventionOutcome: effective ? "EFFECTIVE" : "PARTIAL",
          intensity: effective ? 3 : 4,
          durationMinutes: 15,
        }),
        occurredAt: atLocalTime(anchor, day.index, 10, 15),
      });
    } else if (day.schoolDay && day.index % 3 === 0) {
      const text = "Dia tranquilo, participou da roda de leitura e brincou com dois colegas.";
      entries.push({
        ...base,
        patientId: patients.lucas,
        authorId: users.teacher,
        source: "SCHOOL_LOG",
        category: "SCHOOL_EVENT",
        status: "DONE",
        visibility: "SCHOOL",
        transcriptEnc: enc(text),
        structuredData: asJson({
          ...emptyExtraction,
          summary: "Dia tranquilo na escola, com participação em atividade em grupo.",
          category: "SCHOOL_EVENT",
          behaviors: [{ value: "Participou da roda de leitura", quote: "participou da roda de leitura" }],
        }),
        occurredAt: atLocalTime(anchor, day.index, 11, 0),
      });
    }

    // Therapy sessions on Tuesdays (ABA) and Thursdays (fono).
    if (day.weekday === 2 || day.weekday === 4) {
      const isAba = day.weekday === 2;
      const isLatest = day.index >= SEED_DAYS - 7;
      const text = isAba
        ? "Sessão de ABA: trabalhamos pedido de ajuda com cartão de comunicação; acertou 8 de 10 tentativas."
        : "Sessão de fono: treino de turnos de fala com figuras; manteve atenção por 20 minutos.";
      entries.push({
        ...base,
        patientId: patients.lucas,
        authorId: isAba ? users.therapistAba : users.therapistFono,
        source: "THERAPY_SESSION",
        category: "THERAPY_SESSION",
        status: isLatest ? "NEEDS_REVIEW" : "DONE",
        visibility: "CLINIC_ONLY",
        transcriptEnc: enc(text),
        structuredData: asJson({
          ...emptyExtraction,
          summary: isAba
            ? "Treino de pedido de ajuda com cartão de comunicação."
            : "Treino de turnos de fala com apoio visual.",
          category: "THERAPY_SESSION",
          therapyGoalsWorked: [
            isAba
              ? { value: "Pedido de ajuda com CAA", quote: "pedido de ajuda com cartão de comunicação" }
              : { value: "Turnos de fala", quote: "treino de turnos de fala" },
          ],
        }),
        reviewedById: isLatest ? null : isAba ? users.therapistAba : users.therapistFono,
        reviewedAt: isLatest ? null : atLocalTime(anchor, day.index, 18),
        occurredAt: atLocalTime(anchor, day.index, 15),
      });
    }
  }

  // Marina: a few home entries, no designed pattern.
  for (const index of [2, 6, 11, 15, 20, 24, 28]) {
    const text = "Jantou bem hoje, aceitou arroz e frango. Recusou a salada por causa da textura.";
    entries.push({
      ...base,
      patientId: patients.marina,
      authorId: users.parentMarina,
      source: "HOME_DIARY",
      category: "SLEEP_FEEDING_ROUTINE",
      status: "DONE",
      visibility: "FAMILY",
      transcriptEnc: enc(text),
      structuredData: asJson({
        ...emptyExtraction,
        summary: "Alimentação: aceitou arroz e frango; recusou salada pela textura.",
        category: "SLEEP_FEEDING_ROUTINE",
        feedingNotes: "Recusou salada por causa da textura.",
      }),
      occurredAt: atLocalTime(anchor, index, 19, 30),
    });
  }
  // One fresh upload not yet processed.
  entries.push({
    clinicId: ids.clinic,
    patientId: patients.marina,
    authorId: users.parentMarina,
    source: "HOME_DIARY",
    status: "UPLOADED",
    visibility: "FAMILY",
    audioPath: `${ids.clinic}/${patients.marina}/seed-audio-pendente.webm`,
    occurredAt: atLocalTime(anchor, SEED_DAYS - 1, 9),
  });

  await prisma.timelineEntry.createMany({ data: entries });

  // Reports for Lucas: one approved parent summary, one AI draft for school.
  const approvedContent =
    "# Resumo da semana\n\nO Lucas teve uma semana com bons momentos na terapia. " +
    "Os registros sugerem que as noites mal dormidas podem estar ligadas aos dias mais difíceis na escola; " +
    "vale conversarmos sobre a rotina de sono na próxima consulta.\n\n" +
    "_Rascunho elaborado com apoio de IA e revisado por Bruno Terapeuta, CRP 00/00001 (fictício)._";
  await prisma.report.create({
    data: {
      clinicId: ids.clinic,
      patientId: patients.lucas,
      type: "PARENT_SUMMARY",
      contentMd: approvedContent,
      contentHash: sha256(approvedContent),
      status: "APPROVED",
      periodStart: atLocalTime(anchor, SEED_DAYS - 7, 0),
      periodEnd: atLocalTime(anchor, SEED_DAYS - 1, 23, 59),
      approvedById: users.therapistAba,
      approvedAt: atLocalTime(anchor, SEED_DAYS - 1, 18),
    },
  });
  await prisma.report.create({
    data: {
      clinicId: ids.clinic,
      patientId: patients.lucas,
      type: "SCHOOL_PEI_GUIDANCE",
      contentMd:
        "# Orientações para a escola (rascunho)\n\n- Avisar mudanças de sala com o quadro visual.\n" +
        "- Oferecer o abafador antes do sinal do recreio.",
      status: "DRAFT_AI",
      periodStart: atLocalTime(anchor, SEED_DAYS - 14, 0),
      periodEnd: atLocalTime(anchor, SEED_DAYS - 1, 23, 59),
    },
  });

  const counts = {
    users: await prisma.user.count(),
    patients: await prisma.patient.count(),
    entries: await prisma.timelineEntry.count(),
    reports: await prisma.report.count(),
  };
  console.warn(`Seed fictício criado: ${JSON.stringify(counts)}`);
}

main()
  .catch((error: unknown) => {
    console.error(error instanceof Error ? error.message : "Seed failed");
    process.exitCode = 1;
  })
  .finally(() => prisma.$disconnect());

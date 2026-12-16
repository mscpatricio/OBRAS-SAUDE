"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { requestBaseUrl } from "@/lib/auth/request";
import {
  ForbiddenError,
  addCareTeamMember,
  createPatient,
  removeCareTeamMember,
} from "@/lib/db/clinic-admin";
import { NotFoundError } from "@/lib/db/errors";
import { SchoolSharingRequiredError, revokeInvitation } from "@/lib/db/invitations";
import { listActiveMemberships } from "@/lib/db/memberships";
import { defaultInvitationDeps, sendInvitation } from "@/lib/invitations";
import { getAdminContext } from "./admin-context";

export interface FormState {
  error?: string;
  success?: string;
  devLink?: string;
}

const GENERIC_ERROR = "Não foi possível concluir. Confira os dados e tente de novo.";

function firstIssue(error: z.ZodError): string {
  return error.issues[0]?.message ?? GENERIC_ERROR;
}

function knownError(error: unknown): string | null {
  if (error instanceof SchoolSharingRequiredError) {
    return "O responsável legal ainda não autorizou o compartilhamento com a escola.";
  }
  if (error instanceof ForbiddenError || error instanceof NotFoundError) {
    return "Registro não encontrado ou sem permissão.";
  }
  return null;
}

const newPatientSchema = z.object({
  fullName: z.string().trim().min(3, "Informe o nome completo.").max(200),
  displayName: z.string().trim().min(1, "Informe como a criança é chamada.").max(60),
  birthDate: z.iso.date("Informe a data de nascimento.").transform((d) => new Date(`${d}T00:00:00Z`)),
  supportLevel: z
    .enum(["", "1", "2", "3"])
    .transform((v) => (v === "" ? null : (Number(v) as 1 | 2 | 3))),
});

export async function createPatientAction(_prev: FormState, form: FormData): Promise<FormState> {
  const ctx = await getAdminContext();
  const parsed = newPatientSchema.safeParse(Object.fromEntries(form));
  if (!parsed.success) {
    return { error: firstIssue(parsed.error) };
  }
  if (parsed.data.birthDate > new Date()) {
    return { error: "A data de nascimento não pode estar no futuro." };
  }
  const id = await createPatient(ctx, parsed.data);
  redirect(`/clinic/patients/${id}`);
}

const careTeamSchema = z.object({
  patientId: z.string().min(1).max(64),
  userId: z.string().min(1).max(64),
  specialty: z.enum(["FONO", "TO", "PSICOLOGIA_ABA", "NEUROPEDIATRIA", "OUTRA"], "Escolha a especialidade."),
});

export async function addCareTeamAction(_prev: FormState, form: FormData): Promise<FormState> {
  const ctx = await getAdminContext();
  const parsed = careTeamSchema.safeParse(Object.fromEntries(form));
  if (!parsed.success) {
    return { error: firstIssue(parsed.error) };
  }
  try {
    await addCareTeamMember(ctx, parsed.data);
  } catch (error) {
    return { error: knownError(error) ?? GENERIC_ERROR };
  }
  revalidatePath(`/clinic/patients/${parsed.data.patientId}`);
  return { success: "Profissional adicionado à equipe." };
}

const removeSchema = z.object({ patientId: z.string().min(1).max(64), userId: z.string().min(1).max(64) });

export async function removeCareTeamAction(form: FormData): Promise<void> {
  const ctx = await getAdminContext();
  const parsed = removeSchema.safeParse(Object.fromEntries(form));
  if (parsed.success) {
    await removeCareTeamMember(ctx, parsed.data);
    revalidatePath(`/clinic/patients/${parsed.data.patientId}`);
  }
}

const inviteSchema = z.discriminatedUnion("role", [
  z.object({
    role: z.literal("PARENT"),
    patientId: z.string().min(1).max(64),
    name: z.string().trim().min(2, "Informe o nome.").max(120),
    email: z.email("Informe um e-mail válido.").max(254),
    relationship: z.enum(["MAE", "PAI", "RESPONSAVEL_LEGAL"], "Escolha o vínculo."),
    isLegalGuardian: z
      .enum(["on"])
      .optional()
      .transform((v) => v === "on"),
  }),
  z.object({
    role: z.literal("TEACHER"),
    patientId: z.string().min(1).max(64),
    name: z.string().trim().min(2, "Informe o nome.").max(120),
    email: z.email("Informe um e-mail válido.").max(254),
    schoolName: z.string().trim().min(2, "Informe a escola.").max(160),
    accessExpiresAt: z
      .union([z.literal(""), z.iso.date()])
      .transform((d) => (d === "" ? null : new Date(`${d}T23:59:59-03:00`))),
  }),
]);

export async function inviteAction(_prev: FormState, form: FormData): Promise<FormState> {
  const ctx = await getAdminContext();
  const parsed = inviteSchema.safeParse(Object.fromEntries(form));
  if (!parsed.success) {
    return { error: firstIssue(parsed.error) };
  }
  const clinicName =
    (await listActiveMemberships(ctx.userId)).find((m) => m.clinicId === ctx.clinicId)?.clinicName ?? "";
  try {
    const { devLink } = await sendInvitation(ctx, parsed.data, clinicName, defaultInvitationDeps(await requestBaseUrl()));
    revalidatePath(`/clinic/patients/${parsed.data.patientId}`);
    return { success: `Convite enviado para ${parsed.data.email}. Ele vale por 72 horas.`, devLink: devLink ?? undefined };
  } catch (error) {
    return { error: knownError(error) ?? GENERIC_ERROR };
  }
}

const revokeInviteSchema = z.object({ patientId: z.string().min(1).max(64), invitationId: z.string().min(1).max(64) });

export async function revokeInvitationAction(form: FormData): Promise<void> {
  const ctx = await getAdminContext();
  const parsed = revokeInviteSchema.safeParse(Object.fromEntries(form));
  if (parsed.success) {
    await revokeInvitation(ctx, parsed.data.invitationId).catch(() => undefined);
    revalidatePath(`/clinic/patients/${parsed.data.patientId}`);
  }
}

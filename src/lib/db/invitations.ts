import { createHash, randomBytes } from "node:crypto";
import type { AccessContext } from "@/lib/auth/context";
import { auditInTx, auditStandalone } from "./audit";
import { asAdmin, requirePatientInClinic } from "./clinic-admin";
import { activeConsentGuardianId } from "./consent";
import { getPrisma } from "./client";
import { NotFoundError } from "./errors";

/** Invitations are valid for 72 hours and can be used once (roadmap ETAPA 3, spec 2.4). */
export const INVITATION_TTL_MS = 72 * 60 * 60 * 1000;

export function hashInvitationToken(token: string): string {
  return createHash("sha256").update(token, "utf8").digest("hex");
}

export class SchoolSharingRequiredError extends Error {
  constructor() {
    super("SCHOOL_SHARING consent is required to invite a teacher");
    this.name = "SchoolSharingRequiredError";
  }
}

export class InvitationUnavailableError extends Error {
  constructor(public readonly reason: "invalid" | "used" | "expired" | "revoked" | "consent") {
    super(`Invitation unavailable: ${reason}`);
    this.name = "InvitationUnavailableError";
  }
}

export type InvitationInput =
  | {
      role: "PARENT";
      patientId: string;
      email: string;
      name: string;
      relationship: string;
      isLegalGuardian: boolean;
    }
  | {
      role: "TEACHER";
      patientId: string;
      email: string;
      name: string;
      schoolName: string;
      accessExpiresAt: Date | null;
    };

/**
 * Issues an invitation and returns the raw token ONCE (for the e-mail link).
 * Only its SHA-256 is stored. A teacher invitation requires an active
 * SCHOOL_SHARING consent for the patient.
 */
export async function createInvitation(
  ctx: AccessContext,
  input: InvitationInput,
  now: Date = new Date(),
): Promise<{ invitationId: string; token: string; expiresAt: Date }> {
  return asAdmin(ctx, input.patientId, async (tx) => {
    await requirePatientInClinic(tx, ctx, input.patientId);
    if (input.role === "TEACHER" && !(await activeConsentGuardianId(tx, input.patientId, "SCHOOL_SHARING"))) {
      throw new SchoolSharingRequiredError();
    }
    const token = randomBytes(32).toString("base64url");
    const expiresAt = new Date(now.getTime() + INVITATION_TTL_MS);
    const invitation = await tx.invitation.create({
      data: {
        clinicId: ctx.clinicId,
        patientId: input.patientId,
        email: input.email.toLowerCase(),
        name: input.name,
        role: input.role,
        relationship: input.role === "PARENT" ? input.relationship : null,
        isLegalGuardian: input.role === "PARENT" ? input.isLegalGuardian : false,
        schoolName: input.role === "TEACHER" ? input.schoolName : null,
        accessExpiresAt: input.role === "TEACHER" ? input.accessExpiresAt : null,
        tokenHash: hashInvitationToken(token),
        invitedById: ctx.userId,
        expiresAt,
        createdAt: now,
      },
      select: { id: true },
    });
    await auditInTx(tx, ctx, {
      action: "CREATE_INVITATION",
      resourceType: "Invitation",
      resourceId: invitation.id,
      metadata: { role: input.role, patientId: input.patientId },
    });
    return { invitationId: invitation.id, token, expiresAt };
  });
}

export async function revokeInvitation(ctx: AccessContext, invitationId: string): Promise<void> {
  await asAdmin(ctx, invitationId, async (tx) => {
    const result = await tx.invitation.updateMany({
      where: { id: invitationId, clinicId: ctx.clinicId, usedAt: null, revokedAt: null },
      data: { revokedAt: new Date() },
    });
    if (result.count !== 1) {
      throw new NotFoundError("Invitation");
    }
    await auditInTx(tx, ctx, { action: "REVOKE_INVITATION", resourceType: "Invitation", resourceId: invitationId });
  });
}

export interface InvitationPreview {
  email: string;
  name: string;
  role: "PARENT" | "TEACHER";
  clinicName: string;
  patientDisplayName: string;
  schoolName: string | null;
}

function unavailableReason(
  invitation: { usedAt: Date | null; revokedAt: Date | null; expiresAt: Date } | null,
  now: Date,
): InvitationUnavailableError["reason"] | null {
  if (!invitation) return "invalid";
  if (invitation.usedAt) return "used";
  if (invitation.revokedAt) return "revoked";
  if (invitation.expiresAt <= now) return "expired";
  return null;
}

/**
 * What the invitee sees before accepting. The token is the only credential
 * here (no session yet), so only minimal data is returned.
 */
export async function previewInvitation(token: string, now: Date = new Date()): Promise<InvitationPreview> {
  const invitation = await getPrisma().invitation.findUnique({ where: { tokenHash: hashInvitationToken(token) } });
  const reason = unavailableReason(invitation, now);
  if (reason || !invitation) {
    throw new InvitationUnavailableError(reason ?? "invalid");
  }
  const [clinic, patient] = await Promise.all([
    getPrisma().clinic.findUniqueOrThrow({ where: { id: invitation.clinicId }, select: { name: true } }),
    getPrisma().patient.findUniqueOrThrow({ where: { id: invitation.patientId }, select: { displayName: true } }),
  ]);
  return {
    email: invitation.email,
    name: invitation.name,
    role: invitation.role === "TEACHER" ? "TEACHER" : "PARENT",
    clinicName: clinic.name,
    patientDisplayName: patient.displayName,
    schoolName: invitation.schoolName,
  };
}

/**
 * Redeems the invitation for the authentication account `authUserId` (which
 * the caller created or found for the invited e-mail). Single use: the token is
 * consumed atomically, so two concurrent attempts cannot both succeed.
 * Creates/reactivates the User, Membership and the patient link.
 */
export async function redeemInvitation(
  token: string,
  authUserId: string,
  now: Date = new Date(),
): Promise<{ clinicId: string; patientId: string; role: "PARENT" | "TEACHER" }> {
  const prisma = getPrisma();
  const result = await prisma.$transaction(async (tx) => {
    const invitation = await tx.invitation.findUnique({ where: { tokenHash: hashInvitationToken(token) } });
    const reason = unavailableReason(invitation, now);
    if (reason || !invitation) {
      throw new InvitationUnavailableError(reason ?? "invalid");
    }
    const claimed = await tx.invitation.updateMany({
      where: { id: invitation.id, usedAt: null, revokedAt: null },
      data: { usedAt: now, usedById: authUserId },
    });
    if (claimed.count !== 1) {
      throw new InvitationUnavailableError("used");
    }

    await tx.user.upsert({
      where: { id: authUserId },
      create: { id: authUserId, email: invitation.email, name: invitation.name },
      update: {},
    });
    const role = invitation.role === "TEACHER" ? "TEACHER" : "PARENT";
    await tx.membership.upsert({
      where: { userId_clinicId_role: { userId: authUserId, clinicId: invitation.clinicId, role } },
      create: { userId: authUserId, clinicId: invitation.clinicId, role },
      update: { active: true },
    });

    if (role === "PARENT") {
      await tx.guardianship.upsert({
        where: { patientId_userId: { patientId: invitation.patientId, userId: authUserId } },
        create: {
          patientId: invitation.patientId,
          userId: authUserId,
          relationship: invitation.relationship ?? "RESPONSAVEL_LEGAL",
          isLegalGuardian: invitation.isLegalGuardian,
        },
        update: {},
      });
    } else {
      // Consent may have been revoked after the invitation was sent.
      const grantedById = await activeConsentGuardianId(tx, invitation.patientId, "SCHOOL_SHARING");
      if (!grantedById) {
        throw new InvitationUnavailableError("consent");
      }
      await tx.schoolAccess.upsert({
        where: { patientId_userId: { patientId: invitation.patientId, userId: authUserId } },
        create: {
          patientId: invitation.patientId,
          userId: authUserId,
          schoolName: invitation.schoolName ?? "",
          grantedById,
          expiresAt: invitation.accessExpiresAt,
        },
        update: {
          schoolName: invitation.schoolName ?? "",
          grantedById,
          expiresAt: invitation.accessExpiresAt,
          revokedAt: null,
        },
      });
    }

    await tx.auditLog.create({
      data: {
        clinicId: invitation.clinicId,
        userId: authUserId,
        action: "ACCEPT_INVITATION",
        resourceType: "Invitation",
        resourceId: invitation.id,
        metadata: { role, patientId: invitation.patientId },
      },
    });
    return { clinicId: invitation.clinicId, patientId: invitation.patientId, role } as const;
  });
  return result;
}

/** Records a failed redemption attempt (no clinical data, no token). */
export async function auditFailedRedemption(authUserId: string, reason: string): Promise<void> {
  await auditStandalone(
    { userId: authUserId },
    { action: "ACCESS_DENIED", resourceType: "Invitation", resourceId: "token", metadata: { reason } },
  );
}

/** User id already linked to this e-mail in our database, if any. */
export async function findUserIdByEmail(email: string): Promise<string | null> {
  const user = await getPrisma().user.findUnique({ where: { email: email.toLowerCase() }, select: { id: true } });
  return user?.id ?? null;
}

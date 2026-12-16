import type { AccessContext } from "@/lib/auth/context";
import { decryptField, parseEncryptionKey } from "@/lib/security/crypto";
import type { Prisma } from "@/generated/prisma/client";
import { findAccessiblePatientId } from "./access";
import { auditInTx, auditStandalone } from "./audit";
import { NotFoundError } from "./errors";
import { withAccessContext } from "./rls";

/**
 * What each role sees of a patient:
 *  - THERAPIST / PARENT: everything, with the full name decrypted;
 *  - CLINIC_ADMIN: registration data only (no clinical profile);
 *  - TEACHER: the display name only.
 */
export type PatientView =
  | {
      scope: "clinical";
      id: string;
      displayName: string;
      fullName: string;
      birthDate: Date;
      supportLevel: number | null;
      sensoryProfile: Prisma.JsonValue | null;
    }
  | { scope: "administrative"; id: string; displayName: string; fullName: string; birthDate: Date }
  | { scope: "school"; id: string; displayName: string };

function fieldKey(): Buffer {
  return parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY);
}

/**
 * Loads a patient the caller is linked to. Throws NotFoundError (→ 404) when
 * the patient does not exist, belongs to another clinic, or is not linked to
 * the caller. Every outcome is written to AuditLog.
 */
export async function getPatientForUser(ctx: AccessContext, patientId: string): Promise<PatientView> {
  const view = await withAccessContext(ctx, async (tx) => {
    const id = await findAccessiblePatientId(tx, ctx, patientId);
    if (!id) {
      return null;
    }
    const patient = await tx.patient.findUniqueOrThrow({ where: { id } });
    await auditInTx(tx, ctx, {
      action: "VIEW_PATIENT",
      resourceType: "Patient",
      resourceId: id,
      metadata: { role: ctx.role },
    });

    switch (ctx.role) {
      case "THERAPIST":
      case "PARENT":
        return {
          scope: "clinical",
          id: patient.id,
          displayName: patient.displayName,
          fullName: decryptField(patient.fullNameEnc, fieldKey()),
          birthDate: patient.birthDate,
          supportLevel: patient.supportLevel,
          sensoryProfile: patient.sensoryProfile,
        } satisfies PatientView;
      case "CLINIC_ADMIN":
        return {
          scope: "administrative",
          id: patient.id,
          displayName: patient.displayName,
          fullName: decryptField(patient.fullNameEnc, fieldKey()),
          birthDate: patient.birthDate,
        } satisfies PatientView;
      case "TEACHER":
        return { scope: "school", id: patient.id, displayName: patient.displayName } satisfies PatientView;
    }
  });

  if (!view) {
    await auditStandalone(ctx, {
      action: "ACCESS_DENIED",
      resourceType: "Patient",
      resourceId: patientId,
      metadata: { role: ctx.role },
    });
    throw new NotFoundError("Patient");
  }
  return view;
}

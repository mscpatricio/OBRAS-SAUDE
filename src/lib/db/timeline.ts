import type { AccessContext } from "@/lib/auth/context";
import type {
  EntryCategory,
  EntrySource,
  EntryStatus,
  Prisma,
  Visibility,
} from "@/generated/prisma/client";
import { canReadClinicalContent, findAccessiblePatientId, readableVisibilities } from "./access";
import { auditInTx, auditStandalone } from "./audit";
import { NotFoundError } from "./errors";
import { withAccessContext } from "./rls";

/** Timeline entry as shown in lists. The transcript is never included here. */
export interface TimelineEntryView {
  id: string;
  patientId: string;
  authorId: string;
  source: EntrySource;
  category: EntryCategory | null;
  status: EntryStatus;
  visibility: Visibility;
  structuredData: Prisma.JsonValue | null;
  reviewedAt: Date | null;
  occurredAt: Date;
}

const entryViewSelect = {
  id: true,
  patientId: true,
  authorId: true,
  source: true,
  category: true,
  status: true,
  visibility: true,
  structuredData: true,
  reviewedAt: true,
  occurredAt: true,
} satisfies Prisma.TimelineEntrySelect;

async function deny(ctx: AccessContext, resourceType: string, resourceId: string): Promise<never> {
  await auditStandalone(ctx, {
    action: "ACCESS_DENIED",
    resourceType,
    resourceId,
    metadata: { role: ctx.role },
  });
  throw new NotFoundError(resourceType);
}

/** Entries of a linked patient, filtered by what the caller's role may see. */
export async function listTimelineEntriesForUser(
  ctx: AccessContext,
  patientId: string,
): Promise<TimelineEntryView[]> {
  const entries = await withAccessContext(ctx, async (tx) => {
    if (!canReadClinicalContent(ctx.role)) {
      return null;
    }
    const id = await findAccessiblePatientId(tx, ctx, patientId);
    if (!id) {
      return null;
    }
    const rows = await tx.timelineEntry.findMany({
      where: {
        patientId: id,
        clinicId: ctx.clinicId,
        visibility: { in: readableVisibilities(ctx.role) },
      },
      select: entryViewSelect,
      orderBy: { occurredAt: "desc" },
    });
    await auditInTx(tx, ctx, {
      action: "VIEW_TIMELINE",
      resourceType: "Patient",
      resourceId: id,
      metadata: { role: ctx.role, count: rows.length },
    });
    return rows;
  });

  return entries ?? deny(ctx, "Patient", patientId);
}

/** One entry, if the caller is linked to its patient and may see its visibility. */
export async function getTimelineEntryForUser(
  ctx: AccessContext,
  entryId: string,
): Promise<TimelineEntryView> {
  const entry = await withAccessContext(ctx, async (tx) => {
    if (!canReadClinicalContent(ctx.role)) {
      return null;
    }
    const row = await tx.timelineEntry.findFirst({
      where: { id: entryId, clinicId: ctx.clinicId, visibility: { in: readableVisibilities(ctx.role) } },
      select: entryViewSelect,
    });
    if (!row || !(await findAccessiblePatientId(tx, ctx, row.patientId))) {
      return null;
    }
    await auditInTx(tx, ctx, {
      action: "VIEW_ENTRY",
      resourceType: "TimelineEntry",
      resourceId: row.id,
      metadata: { role: ctx.role },
    });
    return row;
  });

  return entry ?? deny(ctx, "TimelineEntry", entryId);
}

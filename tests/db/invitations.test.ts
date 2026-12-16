import { afterAll, describe, expect, it } from "vitest";
import { getPrisma } from "@/lib/db/client";
import { grantConsent, revokeConsent } from "@/lib/db/consent";
import { getPatientForUser } from "@/lib/db/patients";
import { ForbiddenError } from "@/lib/db/clinic-admin";
import {
  INVITATION_TTL_MS,
  InvitationUnavailableError,
  SchoolSharingRequiredError,
  createInvitation,
  hashInvitationToken,
  redeemInvitation,
} from "@/lib/db/invitations";
import { acceptInvitation, sendInvitation } from "@/lib/invitations";
import { FakeAuthAdmin, FakeEmailSender } from "@/lib/invitations/fakes";
import { createFamily, ctxFor, evidence, seed } from "./fixtures";
import { prisma } from "./prisma";

const admin = ctxFor(seed.users.admin, "CLINIC_ADMIN");
const unique = () => `convidado-${Math.random().toString(36).slice(2, 10)}@teste.autuam.test`;

const parentInvite = (patientId: string, email = unique()) =>
  ({
    role: "PARENT",
    patientId,
    email,
    name: "Pai Convidado",
    relationship: "PAI",
    isLegalGuardian: true,
  }) as const;

const teacherInvite = (patientId: string, email = unique()) =>
  ({
    role: "TEACHER",
    patientId,
    email,
    name: "Professora Convidada",
    schoolName: "Escola Fictícia",
    accessExpiresAt: new Date(Date.now() + 90 * 86_400_000),
  }) as const;

const deps = () => ({ email: new FakeEmailSender(), auth: new FakeAuthAdmin(), baseUrl: "https://app.test" });

afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

describe("issuing invitations", () => {
  it("stores only the token hash, valid for 72 hours", async () => {
    const { patientId } = await createFamily();
    const now = new Date("2026-12-16T12:00:00Z");
    const { invitationId, token, expiresAt } = await createInvitation(admin, parentInvite(patientId), now);
    const row = await prisma.invitation.findUniqueOrThrow({ where: { id: invitationId } });
    expect(row.tokenHash).toBe(hashInvitationToken(token));
    expect(JSON.stringify(row)).not.toContain(token);
    expect(expiresAt.getTime() - now.getTime()).toBe(INVITATION_TTL_MS);
  });

  it("only the clinic admin can invite", async () => {
    const { patientId } = await createFamily();
    for (const ctx of [ctxFor(seed.users.therapistAba, "THERAPIST"), ctxFor(seed.users.parentLucas, "PARENT")]) {
      await expect(createInvitation(ctx, parentInvite(patientId))).rejects.toBeInstanceOf(ForbiddenError);
    }
  });

  it("refuses a teacher invitation without an active SCHOOL_SHARING consent", async () => {
    const { patientId, parent } = await createFamily();
    await expect(createInvitation(admin, teacherInvite(patientId))).rejects.toBeInstanceOf(
      SchoolSharingRequiredError,
    );
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    await expect(createInvitation(admin, teacherInvite(patientId))).resolves.toBeTruthy();
    await revokeConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    await expect(createInvitation(admin, teacherInvite(patientId))).rejects.toBeInstanceOf(
      SchoolSharingRequiredError,
    );
  });

  it("e-mails the link and audits the invitation", async () => {
    const { patientId } = await createFamily();
    const d = deps();
    const { invitationId, devLink } = await sendInvitation(admin, parentInvite(patientId), "Clínica", d);
    expect(d.email.outbox).toHaveLength(1);
    expect(d.email.outbox[0].link).toBe(devLink);
    expect(devLink).toMatch(/^https:\/\/app\.test\/invite\//);
    const audit = await prisma.auditLog.findFirstOrThrow({ where: { resourceId: invitationId } });
    expect(audit).toMatchObject({ action: "CREATE_INVITATION", userId: seed.users.admin });
  });
});

describe("accepting invitations", () => {
  it("a guardian invitation creates the account, membership and guardianship", async () => {
    const { patientId } = await createFamily();
    const email = unique();
    const { token } = await createInvitation(admin, parentInvite(patientId, email));
    const d = deps();
    await acceptInvitation(token, d);

    const userId = d.auth.users.get(email);
    expect(userId).toBeDefined();
    const parent = ctxFor(userId as string, "PARENT");
    await expect(getPatientForUser(parent, patientId)).resolves.toMatchObject({ scope: "clinical" });
    expect(await prisma.guardianship.findFirst({ where: { patientId, userId } })).toMatchObject({
      relationship: "PAI",
      isLegalGuardian: true,
    });
    expect(d.auth.signInLinks).toEqual([email]);
  });

  it("can be used only once", async () => {
    const { patientId } = await createFamily();
    const { token } = await createInvitation(admin, parentInvite(patientId));
    await acceptInvitation(token, deps());
    await expect(acceptInvitation(token, deps())).rejects.toMatchObject({ reason: "used" });
  });

  it("two simultaneous redemptions: exactly one succeeds", async () => {
    const { patientId } = await createFamily();
    const { token } = await createInvitation(admin, parentInvite(patientId));
    const results = await Promise.allSettled([
      redeemInvitation(token, crypto.randomUUID()),
      redeemInvitation(token, crypto.randomUUID()),
    ]);
    expect(results.filter((r) => r.status === "fulfilled")).toHaveLength(1);
  });

  it("expires after 72 hours", async () => {
    const { patientId } = await createFamily();
    const issued = new Date(Date.now() - INVITATION_TTL_MS - 60_000);
    const { token } = await createInvitation(admin, parentInvite(patientId), issued);
    await expect(acceptInvitation(token, deps())).rejects.toMatchObject({ reason: "expired" });
  });

  it("an unknown token is rejected", async () => {
    await expect(acceptInvitation("nao-existe", deps())).rejects.toBeInstanceOf(InvitationUnavailableError);
  });

  it("a teacher invitation grants school access recorded as authorised by the guardian", async () => {
    const { patientId, parent, parentId } = await createFamily();
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    const email = unique();
    const { token } = await createInvitation(admin, teacherInvite(patientId, email));
    const d = deps();
    await acceptInvitation(token, d);
    const teacherId = d.auth.users.get(email) as string;
    expect(await prisma.schoolAccess.findFirst({ where: { patientId, userId: teacherId } })).toMatchObject({
      grantedById: parentId,
      schoolName: "Escola Fictícia",
      revokedAt: null,
    });
    await expect(getPatientForUser(ctxFor(teacherId, "TEACHER"), patientId)).resolves.toMatchObject({
      scope: "school",
    });
  });

  it("revoking SCHOOL_SHARING cancels pending teacher invitations", async () => {
    const { patientId, parent } = await createFamily();
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    const { token } = await createInvitation(admin, teacherInvite(patientId));
    await revokeConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    await expect(acceptInvitation(token, deps())).rejects.toMatchObject({ reason: "revoked" });
  });

  it("acceptance is audited under the new user", async () => {
    const { patientId } = await createFamily();
    const email = unique();
    const { invitationId, token } = await createInvitation(admin, parentInvite(patientId, email));
    const d = deps();
    await acceptInvitation(token, d);
    expect(await prisma.auditLog.findFirst({ where: { resourceId: invitationId, action: "ACCEPT_INVITATION" } }))
      .toMatchObject({ userId: d.auth.users.get(email) });
  });
});

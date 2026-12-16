import { afterAll, describe, expect, it } from "vitest";
import { getPrisma } from "@/lib/db/client";
import {
  ForbiddenError,
  addCareTeamMember,
  createPatient,
  getPatientAdminDetail,
  listPatientsForAdmin,
  removeCareTeamMember,
} from "@/lib/db/clinic-admin";
import { NotFoundError } from "@/lib/db/errors";
import { getPatientForUser } from "@/lib/db/patients";
import { auditActions, createClinicB, ctxFor, seed } from "./fixtures";
import { prisma } from "./prisma";

const admin = ctxFor(seed.users.admin, "CLINIC_ADMIN");
const carla = ctxFor(seed.users.therapistFono, "THERAPIST");

afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

describe("clinic administration", () => {
  it("the admin creates a patient with the full name encrypted, and it is audited", async () => {
    const id = await createPatient(admin, {
      fullName: "Nova Criança Fictícia",
      displayName: "Nova",
      birthDate: new Date("2021-03-03T00:00:00Z"),
      supportLevel: 1,
    });
    const row = await prisma.patient.findUniqueOrThrow({ where: { id } });
    expect(row.clinicId).toBe(seed.clinic);
    expect(row.fullNameEnc).not.toContain("Nova Criança");
    expect(await auditActions(id)).toContain("CREATE_PATIENT");
    expect((await listPatientsForAdmin(admin)).map((p) => p.id)).toContain(id);
  });

  it("non-admins cannot create or list patients", async () => {
    for (const ctx of [carla, ctxFor(seed.users.parentLucas, "PARENT"), ctxFor(seed.users.teacher, "TEACHER")]) {
      await expect(
        createPatient(ctx, { fullName: "X", displayName: "X", birthDate: new Date(), supportLevel: null }),
      ).rejects.toBeInstanceOf(ForbiddenError);
      await expect(listPatientsForAdmin(ctx)).rejects.toBeInstanceOf(ForbiddenError);
    }
  });

  it("adding a therapist to the care team grants access; removing it takes it away", async () => {
    const id = await createPatient(admin, {
      fullName: "Criança Equipe",
      displayName: "Equipe",
      birthDate: new Date("2020-01-01T00:00:00Z"),
      supportLevel: null,
    });
    await expect(getPatientForUser(carla, id)).rejects.toBeInstanceOf(NotFoundError);

    await addCareTeamMember(admin, { patientId: id, userId: seed.users.therapistFono, specialty: "FONO" });
    await expect(getPatientForUser(carla, id)).resolves.toMatchObject({ scope: "clinical" });

    await removeCareTeamMember(admin, { patientId: id, userId: seed.users.therapistFono });
    await expect(getPatientForUser(carla, id)).rejects.toBeInstanceOf(NotFoundError);

    expect(await auditActions(id)).toEqual(expect.arrayContaining(["CREATE_PATIENT"]));
  });

  it("only therapists of the same clinic can join the care team", async () => {
    const b = await createClinicB();
    await expect(
      addCareTeamMember(admin, { patientId: seed.patients.lucas, userId: b.therapistId, specialty: "TO" }),
    ).rejects.toBeInstanceOf(NotFoundError);
    await expect(
      addCareTeamMember(admin, { patientId: seed.patients.lucas, userId: seed.users.parentLucas, specialty: "TO" }),
    ).rejects.toBeInstanceOf(NotFoundError);
  });

  it("the admin cannot manage another clinic's patient", async () => {
    const b = await createClinicB();
    await expect(getPatientAdminDetail(admin, b.patientId)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("the admin detail shows links and consent status but no clinical profile", async () => {
    const detail = await getPatientAdminDetail(admin, seed.patients.lucas);
    expect(detail.careTeam.map((c) => c.specialty).sort()).toEqual(["FONO", "PSICOLOGIA_ABA"]);
    expect(detail.guardians).toHaveLength(1);
    expect(detail.consents).toMatchObject({ AI_PROCESSING: true, SCHOOL_SHARING: true });
    expect(detail).not.toHaveProperty("sensoryProfile");
  });
});

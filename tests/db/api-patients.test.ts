import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { AccessContext } from "@/lib/auth/context";
import { getPrisma } from "@/lib/db/client";
import { createClinicB, ctxFor, seed } from "./fixtures";
import { prisma } from "./prisma";

const session = vi.hoisted(() => ({ ctx: null as AccessContext | null }));

vi.mock("@/lib/auth/session", () => ({
  getApiContext: async () => session.ctx,
}));

const { GET } = await import("@/app/api/patients/[id]/route");

const call = (id: string) => GET(new Request(`http://test/api/patients/${id}`), { params: Promise.resolve({ id }) });

let clinicB: Awaited<ReturnType<typeof createClinicB>>;

beforeAll(async () => {
  clinicB = await createClinicB();
});
beforeEach(() => {
  session.ctx = null;
});
afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

describe("GET /api/patients/[id]", () => {
  it("answers 401 without a session", async () => {
    expect((await call(seed.patients.lucas)).status).toBe(401);
  });

  it("answers 200 for a linked patient", async () => {
    session.ctx = ctxFor(seed.users.therapistAba, "THERAPIST");
    const response = await call(seed.patients.lucas);
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("answers 404 when a clinic A user asks for a clinic B patient", async () => {
    session.ctx = ctxFor(seed.users.therapistAba, "THERAPIST");
    const response = await call(clinicB.patientId);
    expect(response.status).toBe(404);
    expect(await response.json()).toEqual({ error: "Paciente não encontrado." });
  });

  it("answers 404 for an unlinked therapist of the same clinic", async () => {
    session.ctx = ctxFor(seed.users.therapistFono, "THERAPIST");
    expect((await call(seed.patients.marina)).status).toBe(404);
  });

  it("answers the same 404 for a patient that does not exist", async () => {
    session.ctx = ctxFor(seed.users.therapistAba, "THERAPIST");
    expect((await call("nao-existe")).status).toBe(404);
  });
});

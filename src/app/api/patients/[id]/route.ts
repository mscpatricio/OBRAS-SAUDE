import { NextResponse } from "next/server";
import { z } from "zod";
import { getApiContext } from "@/lib/auth/session";
import { NotFoundError } from "@/lib/db/errors";
import { getPatientForUser } from "@/lib/db/patients";

const paramsSchema = z.object({ id: z.string().min(1).max(64) });

const notFound = () => NextResponse.json({ error: "Paciente não encontrado." }, { status: 404 });

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const ctx = await getApiContext();
  if (!ctx) {
    return NextResponse.json({ error: "Faça login para continuar." }, { status: 401 });
  }
  const parsed = paramsSchema.safeParse(await params);
  if (!parsed.success) {
    return notFound();
  }
  try {
    const patient = await getPatientForUser(ctx, parsed.data.id);
    return NextResponse.json({ patient }, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    if (error instanceof NotFoundError) {
      return notFound();
    }
    throw error;
  }
}

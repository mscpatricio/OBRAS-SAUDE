import { NextResponse, type NextRequest } from "next/server";
import { z } from "zod";
import { markSignedIn } from "@/lib/auth/session-cookies";
import { createSupabaseServerClient } from "@/lib/auth/supabase/server";
import { auditStandalone } from "@/lib/db/audit";

const querySchema = z.object({ code: z.string().min(1).max(512) });

/** Magic-link landing: exchanges the one-time code for a session. */
export async function GET(request: NextRequest): Promise<NextResponse> {
  const parsed = querySchema.safeParse({ code: request.nextUrl.searchParams.get("code") });
  const supabase = await createSupabaseServerClient();
  const fail = NextResponse.redirect(new URL("/login?erro=link-invalido", request.url));
  if (!parsed.success || !supabase) {
    return fail;
  }
  const { data, error } = await supabase.auth.exchangeCodeForSession(parsed.data.code);
  if (error || !data.user) {
    return fail;
  }
  await markSignedIn(data.user.id);
  await auditStandalone(
    { userId: data.user.id },
    { action: "SIGN_IN", resourceType: "User", resourceId: data.user.id, metadata: { method: "magic_link" } },
  );
  return NextResponse.redirect(new URL("/home", request.url));
}

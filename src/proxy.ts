import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { isIdleExpired } from "@/lib/auth/context";
import {
  COOKIE_LAST_SEEN,
  COOKIE_MEMBERSHIP,
  COOKIE_PROFESSIONAL,
  getSupabaseConfig,
} from "@/lib/auth/supabase/config";

/**
 * Runs on every request (Next.js 16 `proxy`, formerly `middleware`):
 *  1. refreshes the Supabase session cookies;
 *  2. ends a professional's session after 30 minutes without activity (spec 2.4).
 * Authorization itself happens server-side in getContext() and src/lib/db.
 */
export async function proxy(request: NextRequest): Promise<NextResponse> {
  const config = getSupabaseConfig();
  if (!config) {
    return NextResponse.next({ request });
  }

  let response = NextResponse.next({ request });
  const supabase = createServerClient(config.url, config.anonKey, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (toSet) => {
        for (const { name, value } of toSet) {
          request.cookies.set(name, value);
        }
        response = NextResponse.next({ request });
        for (const { name, value, options } of toSet) {
          response.cookies.set(name, value, options);
        }
      },
    },
  });

  const { data } = await supabase.auth.getUser();
  if (!data.user) {
    return response;
  }

  const now = Date.now();
  const isProfessional = request.cookies.get(COOKIE_PROFESSIONAL)?.value === "1";
  const lastSeen = Number(request.cookies.get(COOKIE_LAST_SEEN)?.value);

  if (isProfessional && isIdleExpired(lastSeen, now)) {
    await supabase.auth.signOut();
    const login = request.nextUrl.clone();
    login.pathname = "/login";
    login.search = "?motivo=inatividade";
    const redirect = NextResponse.redirect(login);
    for (const cookie of response.cookies.getAll()) {
      redirect.cookies.set(cookie);
    }
    for (const name of [COOKIE_MEMBERSHIP, COOKIE_PROFESSIONAL, COOKIE_LAST_SEEN]) {
      redirect.cookies.delete(name);
    }
    return redirect;
  }

  response.cookies.set(COOKIE_LAST_SEEN, String(now), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
  });
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|webp)$).*)"],
};

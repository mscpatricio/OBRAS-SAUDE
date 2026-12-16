import { NextResponse, type NextRequest } from "next/server";

/**
 * Next.js 16 renamed `middleware` to `proxy` (spec 4.2 still says middleware.ts).
 * Placeholder: session refresh, RBAC route guards and the 30-minute
 * inactivity timeout for professionals arrive in ETAPA 2.
 */
export function proxy(_request: NextRequest): NextResponse {
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|webp)$).*)"],
};

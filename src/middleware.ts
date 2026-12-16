import { NextResponse, type NextRequest } from "next/server";

/**
 * Placeholder. Session refresh, RBAC route guards and the 30-minute
 * inactivity timeout for professionals arrive in ETAPA 2.
 */
export function middleware(_request: NextRequest): NextResponse {
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|webp)$).*)"],
};

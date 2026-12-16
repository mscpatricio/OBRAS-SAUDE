import Link from "next/link";
import { Button } from "@/components/ui/button";
import { signOutAction } from "@/lib/auth/actions";
import { ROLE_LABELS } from "@/lib/auth/labels";
import { getContext } from "@/lib/auth/session";
import { listActiveMemberships } from "@/lib/db/memberships";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const ctx = await getContext();
  const memberships = await listActiveMemberships(ctx.userId);
  const current = memberships.find((m) => m.clinicId === ctx.clinicId && m.role === ctx.role);

  return (
    <div className="min-h-screen">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
        <Link href="/home" className="text-lg font-semibold">
          Autuam
        </Link>
        <div className="flex items-center gap-3 text-sm">
          <span>
            {current?.clinicName} · {ROLE_LABELS[ctx.role]}
          </span>
          {memberships.length > 1 ? (
            <Link href="/select-clinic" className="underline underline-offset-4">
              Trocar
            </Link>
          ) : null}
          <form action={signOutAction}>
            <Button type="submit" variant="ghost" size="sm">
              Sair
            </Button>
          </form>
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-4">{children}</main>
    </div>
  );
}

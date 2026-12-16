import type { Metadata } from "next";
import Link from "next/link";
import { ShieldCheck, Users } from "lucide-react";
import { getContext } from "@/lib/auth/session";

export const metadata: Metadata = { title: "Início — Autuam" };

const linkClass =
  "flex items-center gap-3 rounded-lg border p-4 text-lg hover:bg-muted focus-visible:bg-muted focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50";

export default async function HomePage() {
  const ctx = await getContext();
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold">Início</h1>
      <nav aria-label="Atalhos" className="grid gap-3 sm:grid-cols-2">
        {ctx.role === "CLINIC_ADMIN" ? (
          <Link href="/clinic" className={linkClass}>
            <Users aria-hidden="true" /> Pacientes, equipe e convites
          </Link>
        ) : null}
        {ctx.role === "PARENT" ? (
          <Link href="/consent" className={linkClass}>
            <ShieldCheck aria-hidden="true" /> Autorizações (consentimento)
          </Link>
        ) : null}
      </nav>
      <p className="text-muted-foreground">Diário, linha do tempo e revisão chegam nas próximas etapas.</p>
    </section>
  );
}

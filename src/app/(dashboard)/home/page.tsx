import type { Metadata } from "next";

export const metadata: Metadata = { title: "Início — Autuam" };

export default function HomePage() {
  return (
    <section className="space-y-2">
      <h1 className="text-2xl font-semibold">Início</h1>
      <p className="text-muted-foreground">As telas de pacientes, diário e revisão chegam nas próximas etapas.</p>
    </section>
  );
}

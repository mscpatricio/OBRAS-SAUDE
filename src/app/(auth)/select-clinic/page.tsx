import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Building2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ROLE_LABELS } from "@/lib/auth/labels";
import { resolveSession } from "@/lib/auth/session";
import { selectClinicAction } from "./actions";

export const metadata: Metadata = { title: "Escolher clínica — Autuam" };

export default async function SelectClinicPage() {
  const session = await resolveSession();
  if (session.kind === "signed-out" || session.kind === "auth-not-configured") {
    redirect("/login");
  }
  if (session.kind === "no-membership") {
    redirect("/login?erro=sem-vinculo");
  }
  if (session.kind !== "select-clinic") {
    redirect("/home");
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1 className="text-2xl font-semibold">Escolha onde você quer entrar</h1>
        </CardTitle>
        <CardDescription>Você tem acesso a mais de uma clínica ou papel.</CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="space-y-3">
          {session.memberships.map((m) => (
            <li key={m.id}>
              <form action={selectClinicAction}>
                <input type="hidden" name="membershipId" value={m.id} />
                <Button type="submit" variant="outline" size="lg" className="h-auto w-full justify-start py-3 text-left">
                  <Building2 aria-hidden="true" />
                  <span>
                    <span className="block font-medium">{m.clinicName}</span>
                    <span className="block text-muted-foreground">{ROLE_LABELS[m.role]}</span>
                  </span>
                </Button>
              </form>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

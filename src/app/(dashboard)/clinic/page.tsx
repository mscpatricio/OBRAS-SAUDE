import type { Metadata } from "next";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { listPatientsForAdmin } from "@/lib/db/clinic-admin";
import { formatDate } from "@/lib/format";
import { getAdminContext } from "./admin-context";
import { NewPatientForm } from "./new-patient-form";

export const metadata: Metadata = { title: "Pacientes — Autuam" };

export default async function ClinicPage() {
  const ctx = await getAdminContext();
  const patients = await listPatientsForAdmin(ctx);

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold">Pacientes da clínica</h1>

      <section aria-labelledby="list-title" className="space-y-3">
        <h2 id="list-title" className="text-lg font-medium">
          Cadastrados ({patients.length})
        </h2>
        {patients.length === 0 ? (
          <p className="text-muted-foreground">Nenhum paciente cadastrado ainda.</p>
        ) : (
          <ul className="divide-y rounded-lg border">
            {patients.map((p) => (
              <li key={p.id}>
                <Link
                  href={`/clinic/patients/${p.id}`}
                  className="flex flex-wrap items-center justify-between gap-2 p-3 hover:bg-muted focus-visible:bg-muted"
                >
                  <span className="font-medium">{p.displayName}</span>
                  <span className="text-sm text-muted-foreground">
                    Nasc. {formatDate(p.birthDate)} · {p.careTeamCount} na equipe · {p.guardianCount} responsável(is)
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Card>
        <CardHeader>
          <CardTitle>
            <h2 className="text-lg font-medium">Novo paciente</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <NewPatientForm />
        </CardContent>
      </Card>
    </div>
  );
}

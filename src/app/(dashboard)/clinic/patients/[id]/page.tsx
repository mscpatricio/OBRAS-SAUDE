import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Badge } from "@/components/consent-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CONSENT_SCOPES, CONSENT_SCOPE_LABELS } from "@/lib/consent/scopes";
import { getPatientAdminDetail } from "@/lib/db/clinic-admin";
import { NotFoundError } from "@/lib/db/errors";
import { formatDate, formatDateTime } from "@/lib/format";
import { removeCareTeamAction, revokeInvitationAction } from "../../actions";
import { getAdminContext } from "../../admin-context";
import { AddCareTeamForm, InviteGuardianForm, InviteTeacherForm } from "./forms";

export const metadata: Metadata = { title: "Paciente — Autuam" };

const RELATIONSHIP: Record<string, string> = { MAE: "Mãe", PAI: "Pai", RESPONSAVEL_LEGAL: "Responsável legal" };

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2 className="text-lg font-medium">{title}</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  );
}

export default async function PatientAdminPage({ params }: { params: Promise<{ id: string }> }) {
  const ctx = await getAdminContext();
  const { id } = await params;
  const detail = await getPatientAdminDetail(ctx, id).catch((error: unknown) => {
    if (error instanceof NotFoundError) notFound();
    throw error;
  });
  const now = new Date();

  return (
    <div className="space-y-6">
      <div>
        <Link href="/clinic" className="text-sm underline underline-offset-4">
          ← Pacientes
        </Link>
        <h1 className="mt-2 text-2xl font-semibold">{detail.displayName}</h1>
        <p className="text-muted-foreground">
          {detail.fullName} · nascimento {formatDate(detail.birthDate)}
        </p>
      </div>

      <Section title="Consentimentos do responsável legal">
        <ul className="space-y-1">
          {CONSENT_SCOPES.map((scope) => (
            <li key={scope} className="flex items-center justify-between gap-2">
              <span>{CONSENT_SCOPE_LABELS[scope]}</span>
              <Badge on={detail.consents[scope]} />
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted-foreground">Só o responsável legal pode dar ou retirar, na tela dele.</p>
      </Section>

      <Section title="Equipe de cuidado">
        <ul className="divide-y">
          {detail.careTeam
            .filter((c) => c.active)
            .map((c) => (
              <li key={c.userId} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  {c.name} <span className="text-sm text-muted-foreground">· {c.specialty}</span>
                </span>
                <form action={removeCareTeamAction}>
                  <input type="hidden" name="patientId" value={detail.id} />
                  <input type="hidden" name="userId" value={c.userId} />
                  <Button type="submit" variant="ghost" size="sm">
                    Remover
                  </Button>
                </form>
              </li>
            ))}
        </ul>
        <AddCareTeamForm patientId={detail.id} therapists={detail.availableTherapists} />
      </Section>

      <Section title="Responsáveis">
        {detail.guardians.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhum responsável vinculado ainda.</p>
        ) : (
          <ul className="divide-y">
            {detail.guardians.map((g) => (
              <li key={g.userId} className="py-2">
                {g.name}{" "}
                <span className="text-sm text-muted-foreground">
                  · {RELATIONSHIP[g.relationship] ?? g.relationship}
                  {g.isLegalGuardian ? " · responsável legal" : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
        <h3 className="font-medium">Convidar responsável</h3>
        <InviteGuardianForm patientId={detail.id} />
      </Section>

      <Section title="Escola">
        {detail.schoolAccess.length > 0 ? (
          <ul className="divide-y">
            {detail.schoolAccess.map((s) => {
              const active = !s.revokedAt && (!s.expiresAt || s.expiresAt > now);
              return (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span>
                    {s.teacherName} <span className="text-sm text-muted-foreground">· {s.schoolName}</span>
                  </span>
                  <span className="text-sm">
                    {active ? (s.expiresAt ? `Ativo até ${formatDate(s.expiresAt)}` : "Ativo") : "Sem acesso"}
                  </span>
                </li>
              );
            })}
          </ul>
        ) : null}
        <h3 className="font-medium">Convidar professor(a)</h3>
        <InviteTeacherForm patientId={detail.id} allowed={detail.consents.SCHOOL_SHARING} />
      </Section>

      {detail.pendingInvitations.length > 0 ? (
        <Section title="Convites pendentes">
          <ul className="divide-y">
            {detail.pendingInvitations.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  {i.name}{" "}
                  <span className="text-sm text-muted-foreground">
                    · {i.role === "TEACHER" ? "professor(a)" : "responsável"} · vence {formatDateTime(i.expiresAt)}
                  </span>
                </span>
                <form action={revokeInvitationAction}>
                  <input type="hidden" name="patientId" value={detail.id} />
                  <input type="hidden" name="invitationId" value={i.id} />
                  <Button type="submit" variant="ghost" size="sm">
                    Cancelar convite
                  </Button>
                </form>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}

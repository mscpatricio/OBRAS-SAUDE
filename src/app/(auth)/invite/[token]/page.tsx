import type { Metadata } from "next";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InvitationUnavailableError, previewInvitation } from "@/lib/invitations";
import { AcceptForm } from "./accept-form";

export const metadata: Metadata = { title: "Convite — Autuam", referrer: "no-referrer" };

export default async function InvitePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const preview = await previewInvitation(token).catch((error: unknown) => {
    if (error instanceof InvitationUnavailableError) return null;
    throw error;
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1 className="text-2xl font-semibold">Convite para o Autuam</h1>
        </CardTitle>
        {preview ? (
          <CardDescription>
            {preview.clinicName} convidou você, {preview.name}, para acompanhar {preview.patientDisplayName}
            {preview.role === "TEACHER" ? ` como professor(a) (${preview.schoolName}).` : " como responsável."}
          </CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {preview ? (
          <>
            {preview.role === "TEACHER" ? (
              <p className="text-sm">
                Você poderá registrar ocorrências da escola e ver as orientações pedagógicas aprovadas pela clínica.
                Laudos, prontuário e o diário da família não ficam visíveis para a escola.
              </p>
            ) : (
              <p className="text-sm">
                Você poderá registrar o dia a dia em áudio ou texto e ver os resumos aprovados pela clínica.
              </p>
            )}
            <AcceptForm token={token} email={preview.email} />
          </>
        ) : (
          <p role="alert">Este convite não é válido, já foi usado, foi cancelado ou venceu. Peça um novo à clínica.</p>
        )}
      </CardContent>
    </Card>
  );
}

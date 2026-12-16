import type { Metadata } from "next";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getSupabaseConfig } from "@/lib/auth/supabase/config";
import { LoginForms } from "./login-forms";

export const metadata: Metadata = { title: "Entrar — Autuam" };

const NOTICES: Record<string, string> = {
  inatividade: "Sua sessão foi encerrada após 30 minutos sem atividade. Entre novamente.",
  "sem-vinculo": "Sua conta ainda não tem vínculo ativo com nenhuma clínica. Fale com a clínica.",
  "link-invalido": "O link de acesso expirou ou já foi usado. Peça um novo.",
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ motivo?: string; erro?: string }>;
}) {
  const params = await searchParams;
  const notice = NOTICES[params.motivo ?? params.erro ?? ""];
  const configured = getSupabaseConfig() !== null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1 className="text-2xl font-semibold">Entrar no Autuam</h1>
        </CardTitle>
        <CardDescription>Use o e-mail cadastrado pela clínica.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {notice ? (
          <p role="status" className="rounded-md bg-muted p-3 text-sm">
            {notice}
          </p>
        ) : null}
        {configured ? (
          <LoginForms />
        ) : (
          <p role="alert" className="rounded-md border p-3 text-sm">
            O login ainda não está configurado neste ambiente (faltam as chaves do Supabase).
          </p>
        )}
      </CardContent>
    </Card>
  );
}

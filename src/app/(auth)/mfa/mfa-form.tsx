"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createSupabaseBrowserClient } from "@/lib/auth/supabase/browser";

type Step =
  | { kind: "loading" }
  | { kind: "enroll"; factorId: string; qrCode: string; secret: string }
  | { kind: "verify"; factorId: string }
  | { kind: "error"; message: string };

/**
 * TOTP second factor, mandatory for CLINIC_ADMIN and THERAPIST (spec 2.4).
 * First visit: enrol (QR code + manual key). Later visits: just the code.
 */
export function MfaForm() {
  const router = useRouter();
  const [step, setStep] = useState<Step>(() =>
    createSupabaseBrowserClient()
      ? { kind: "loading" }
      : { kind: "error", message: "O login ainda não está configurado neste ambiente." },
  );
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    const supabase = createSupabaseBrowserClient();
    if (!supabase) {
      return;
    }
    void (async () => {
      const { data, error: listError } = await supabase.auth.mfa.listFactors();
      if (listError) {
        setStep({ kind: "error", message: "Não foi possível carregar a verificação. Tente de novo." });
        return;
      }
      const verified = data.totp.find((f) => f.status === "verified");
      if (verified) {
        setStep({ kind: "verify", factorId: verified.id });
        return;
      }
      // Discard half-finished enrolments before starting a new one.
      for (const factor of data.all.filter((f) => f.factor_type === "totp" && f.status !== "verified")) {
        await supabase.auth.mfa.unenroll({ factorId: factor.id });
      }
      const { data: enrolled, error: enrollError } = await supabase.auth.mfa.enroll({
        factorType: "totp",
        friendlyName: "Autuam",
      });
      if (enrollError || !enrolled) {
        setStep({ kind: "error", message: "Não foi possível iniciar o cadastro do aplicativo autenticador." });
        return;
      }
      setStep({
        kind: "enroll",
        factorId: enrolled.id,
        qrCode: enrolled.totp.qr_code,
        secret: enrolled.totp.secret,
      });
    })();
  }, []);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step.kind !== "enroll" && step.kind !== "verify") {
      return;
    }
    const supabase = createSupabaseBrowserClient();
    if (!supabase) {
      return;
    }
    setPending(true);
    setError(null);
    const { error: verifyError } = await supabase.auth.mfa.challengeAndVerify({
      factorId: step.factorId,
      code: code.trim(),
    });
    setPending(false);
    if (verifyError) {
      setError("Código inválido ou expirado. Confira o aplicativo e tente de novo.");
      return;
    }
    router.replace("/home");
    router.refresh();
  }

  if (step.kind === "loading") {
    return <p role="status">Carregando…</p>;
  }
  if (step.kind === "error") {
    return <p role="alert">{step.message}</p>;
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {step.kind === "enroll" ? (
        <div className="space-y-3">
          <p>
            Abra um aplicativo autenticador (Google Authenticator, Microsoft Authenticator ou similar) e
            leia o QR code abaixo.
          </p>
          {/* eslint-disable-next-line @next/next/no-img-element -- data URL from Supabase */}
          <img src={step.qrCode} alt="QR code para cadastrar o Autuam no aplicativo autenticador" className="mx-auto size-48" />
          <p className="text-sm text-muted-foreground">
            Sem câmera? Digite esta chave no aplicativo: <code className="break-all">{step.secret}</code>
          </p>
        </div>
      ) : (
        <p>Digite o código de 6 dígitos do seu aplicativo autenticador.</p>
      )}
      <div className="space-y-2">
        <Label htmlFor="mfa-code">Código</Label>
        <Input
          id="mfa-code"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]{6}"
          maxLength={6}
          required
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
      </div>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? "Verificando…" : "Confirmar"}
      </Button>
    </form>
  );
}

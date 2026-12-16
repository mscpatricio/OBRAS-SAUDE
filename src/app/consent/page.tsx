import type { Metadata } from "next";
import Link from "next/link";
import Markdown from "react-markdown";
import { Badge } from "@/components/consent-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getContext } from "@/lib/auth/session";
import { CONSENT_SCOPES, CONSENT_SCOPE_LABELS } from "@/lib/consent/scopes";
import { loadConsentTerm } from "@/lib/consent/terms";
import { listConsentsForGuardian } from "@/lib/db/consent";
import { formatDateTime } from "@/lib/format";
import { consentAction } from "./actions";

export const metadata: Metadata = { title: "Consentimento — Autuam" };

const prose = "space-y-3 [&_h1]:text-xl [&_h1]:font-semibold [&_h2]:text-lg [&_h2]:font-medium [&_ul]:list-disc [&_ul]:space-y-1 [&_ul]:pl-5 [&_blockquote]:rounded-md [&_blockquote]:border [&_blockquote]:border-destructive/40 [&_blockquote]:p-3";

export default async function ConsentPage() {
  const ctx = await getContext();
  const [term, children] = await Promise.all([loadConsentTerm(), listConsentsForGuardian(ctx)]);

  return (
    <main className="mx-auto max-w-3xl space-y-6 p-4">
      <Link href="/home" className="text-sm underline underline-offset-4">
        ← Início
      </Link>
      <div className={prose}>
        <Markdown>{term.intro}</Markdown>
      </div>

      {children.length === 0 ? (
        <p role="status" className="rounded-md bg-muted p-3">
          Só o responsável legal da criança pode dar ou retirar estas autorizações.
        </p>
      ) : (
        children.map((child) => (
          <section key={child.patientId} aria-labelledby={`child-${child.patientId}`} className="space-y-4">
            <h2 id={`child-${child.patientId}`} className="text-xl font-semibold">
              Autorizações para {child.displayName}
            </h2>
            {CONSENT_SCOPES.map((scope) => {
              const state = child.scopes[scope];
              return (
                <Card key={scope}>
                  <CardHeader>
                    <CardTitle>
                      <span className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-base font-medium">{CONSENT_SCOPE_LABELS[scope]}</span>
                        <Badge on={state.active} />
                      </span>
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className={prose}>
                      <Markdown>{term.scopes[scope]}</Markdown>
                    </div>
                    {state.active && state.since ? (
                      <p className="text-sm text-muted-foreground">Autorizado em {formatDateTime(state.since)}.</p>
                    ) : null}
                    <form action={consentAction}>
                      <input type="hidden" name="patientId" value={child.patientId} />
                      <input type="hidden" name="scope" value={scope} />
                      <input type="hidden" name="decision" value={state.active ? "revoke" : "grant"} />
                      <Button type="submit" size="lg" variant={state.active ? "outline" : "default"}>
                        {state.active ? "Retirar autorização" : "Autorizar"}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              );
            })}
          </section>
        ))
      )}

      <div className={prose}>
        <Markdown>{term.closing}</Markdown>
      </div>
      <p className="text-xs text-muted-foreground">
        Termo versão {term.version} · código de conferência {term.hash.slice(0, 12)}
      </p>
    </main>
  );
}

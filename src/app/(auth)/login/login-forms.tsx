"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { type LoginState, magicLinkAction, passwordLoginAction } from "./actions";

function Message({ state }: { state: LoginState }) {
  if (state.error) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {state.error}
      </p>
    );
  }
  if (state.info) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        {state.info}
      </p>
    );
  }
  return null;
}

export function LoginForms() {
  const [passwordState, passwordAction, passwordPending] = useActionState(passwordLoginAction, {});
  const [linkState, linkAction, linkPending] = useActionState(magicLinkAction, {});

  return (
    <div className="space-y-8">
      <form action={passwordAction} className="space-y-4" aria-labelledby="password-title">
        <h2 id="password-title" className="text-base font-medium">
          Entrar com senha
        </h2>
        <div className="space-y-2">
          <Label htmlFor="password-email">E-mail</Label>
          <Input id="password-email" name="email" type="email" autoComplete="email" required />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Senha</Label>
          <Input id="password" name="password" type="password" autoComplete="current-password" required />
        </div>
        <Message state={passwordState} />
        <Button type="submit" size="lg" className="w-full" disabled={passwordPending}>
          {passwordPending ? "Entrando…" : "Entrar"}
        </Button>
      </form>

      <div className="flex items-center gap-3 text-sm text-muted-foreground" aria-hidden="true">
        <span className="h-px flex-1 bg-border" /> ou <span className="h-px flex-1 bg-border" />
      </div>

      <form action={linkAction} className="space-y-4" aria-labelledby="link-title">
        <h2 id="link-title" className="text-base font-medium">
          Receber link de acesso por e-mail
        </h2>
        <div className="space-y-2">
          <Label htmlFor="link-email">E-mail</Label>
          <Input id="link-email" name="email" type="email" autoComplete="email" required />
        </div>
        <Message state={linkState} />
        <Button type="submit" size="lg" variant="outline" className="w-full" disabled={linkPending}>
          {linkPending ? "Enviando…" : "Enviar link"}
        </Button>
      </form>
    </div>
  );
}

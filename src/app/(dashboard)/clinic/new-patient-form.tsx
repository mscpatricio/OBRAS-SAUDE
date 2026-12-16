"use client";

import { useActionState } from "react";
import { FormMessage, selectClassName } from "@/components/form-message";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { type FormState, createPatientAction } from "./actions";

export function NewPatientForm() {
  const [state, action, pending] = useActionState<FormState, FormData>(createPatientAction, {});
  return (
    <form action={action} className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-2 sm:col-span-2">
        <Label htmlFor="fullName">Nome completo</Label>
        <Input id="fullName" name="fullName" required autoComplete="off" />
        <p className="text-xs text-muted-foreground">Guardado criptografado.</p>
      </div>
      <div className="space-y-2">
        <Label htmlFor="displayName">Como a criança é chamada</Label>
        <Input id="displayName" name="displayName" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="birthDate">Data de nascimento</Label>
        <Input id="birthDate" name="birthDate" type="date" required />
      </div>
      <div className="space-y-2">
        <Label htmlFor="supportLevel">Nível de suporte (opcional)</Label>
        <select id="supportLevel" name="supportLevel" defaultValue="" className={selectClassName}>
          <option value="">Não informado</option>
          <option value="1">Nível 1</option>
          <option value="2">Nível 2</option>
          <option value="3">Nível 3</option>
        </select>
      </div>
      <div className="sm:col-span-2 space-y-2">
        <FormMessage error={state.error} />
        <Button type="submit" size="lg" disabled={pending}>
          {pending ? "Salvando…" : "Cadastrar paciente"}
        </Button>
      </div>
    </form>
  );
}

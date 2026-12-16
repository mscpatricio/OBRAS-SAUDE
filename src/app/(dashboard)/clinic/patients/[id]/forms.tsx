"use client";

import { useActionState } from "react";
import { FormMessage, selectClassName } from "@/components/form-message";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { type FormState, addCareTeamAction, inviteAction } from "../../actions";

const SPECIALTIES = [
  ["FONO", "Fonoaudiologia"],
  ["TO", "Terapia ocupacional"],
  ["PSICOLOGIA_ABA", "Psicologia / ABA"],
  ["NEUROPEDIATRIA", "Neuropediatria"],
  ["OUTRA", "Outra"],
] as const;

export function AddCareTeamForm({
  patientId,
  therapists,
}: {
  patientId: string;
  therapists: { userId: string; name: string }[];
}) {
  const [state, action, pending] = useActionState<FormState, FormData>(addCareTeamAction, {});
  if (therapists.length === 0) {
    return <p className="text-sm text-muted-foreground">Todos os terapeutas da clínica já estão na equipe.</p>;
  }
  return (
    <form action={action} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <input type="hidden" name="patientId" value={patientId} />
      <div className="space-y-2">
        <Label htmlFor="ct-user">Terapeuta</Label>
        <select id="ct-user" name="userId" required className={selectClassName} defaultValue="">
          <option value="" disabled>
            Escolha
          </option>
          {therapists.map((t) => (
            <option key={t.userId} value={t.userId}>
              {t.name}
            </option>
          ))}
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="ct-specialty">Especialidade</Label>
        <select id="ct-specialty" name="specialty" required className={selectClassName} defaultValue="">
          <option value="" disabled>
            Escolha
          </option>
          {SPECIALTIES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <Button type="submit" disabled={pending}>
        Adicionar
      </Button>
      <div className="sm:col-span-3">
        <FormMessage error={state.error} success={state.success} />
      </div>
    </form>
  );
}

function DevLink({ link }: { link?: string }) {
  if (!link) return null;
  return (
    <p className="rounded-md border border-dashed p-2 text-xs">
      <strong>Modo de desenvolvimento</strong> (nenhum provedor de e-mail configurado). Link do convite:{" "}
      <a href={link} className="break-all underline">
        {link}
      </a>
    </p>
  );
}

export function InviteGuardianForm({ patientId }: { patientId: string }) {
  const [state, action, pending] = useActionState<FormState, FormData>(inviteAction, {});
  return (
    <form action={action} className="grid gap-3 sm:grid-cols-2">
      <input type="hidden" name="role" value="PARENT" />
      <input type="hidden" name="patientId" value={patientId} />
      <div className="space-y-2">
        <Label htmlFor="g-name">Nome</Label>
        <Input id="g-name" name="name" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="g-email">E-mail</Label>
        <Input id="g-email" name="email" type="email" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="g-relationship">Vínculo</Label>
        <select id="g-relationship" name="relationship" required className={selectClassName} defaultValue="">
          <option value="" disabled>
            Escolha
          </option>
          <option value="MAE">Mãe</option>
          <option value="PAI">Pai</option>
          <option value="RESPONSAVEL_LEGAL">Outro responsável legal</option>
        </select>
      </div>
      <label className="flex items-center gap-2 self-end text-sm">
        <input type="checkbox" name="isLegalGuardian" defaultChecked className="size-4" />
        É responsável legal (pode dar e retirar consentimentos)
      </label>
      <div className="space-y-2 sm:col-span-2">
        <FormMessage error={state.error} success={state.success} />
        <DevLink link={state.devLink} />
        <Button type="submit" disabled={pending}>
          {pending ? "Enviando…" : "Enviar convite"}
        </Button>
      </div>
    </form>
  );
}

export function InviteTeacherForm({ patientId, allowed }: { patientId: string; allowed: boolean }) {
  const [state, action, pending] = useActionState<FormState, FormData>(inviteAction, {});
  if (!allowed) {
    return (
      <p className="text-sm text-muted-foreground">
        Para convidar professores, o responsável legal precisa autorizar o compartilhamento com a escola na tela de
        consentimento.
      </p>
    );
  }
  return (
    <form action={action} className="grid gap-3 sm:grid-cols-2">
      <input type="hidden" name="role" value="TEACHER" />
      <input type="hidden" name="patientId" value={patientId} />
      <div className="space-y-2">
        <Label htmlFor="t-name">Nome</Label>
        <Input id="t-name" name="name" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="t-email">E-mail</Label>
        <Input id="t-email" name="email" type="email" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="t-school">Escola</Label>
        <Input id="t-school" name="schoolName" required autoComplete="off" />
      </div>
      <div className="space-y-2">
        <Label htmlFor="t-expires">Acesso até (fim do ano letivo)</Label>
        <Input id="t-expires" name="accessExpiresAt" type="date" />
      </div>
      <div className="space-y-2 sm:col-span-2">
        <FormMessage error={state.error} success={state.success} />
        <DevLink link={state.devLink} />
        <Button type="submit" disabled={pending}>
          {pending ? "Enviando…" : "Enviar convite"}
        </Button>
      </div>
    </form>
  );
}

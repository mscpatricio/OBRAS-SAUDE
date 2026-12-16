"use server";

import { z } from "zod";
import { requestBaseUrl } from "@/lib/auth/request";
import { InvitationUnavailableError, acceptInvitation, defaultInvitationDeps } from "@/lib/invitations";

export interface AcceptState {
  done?: boolean;
  error?: string;
}

const schema = z.object({ token: z.string().min(16).max(128) });

const REASONS: Record<InvitationUnavailableError["reason"], string> = {
  invalid: "Este convite não é válido.",
  used: "Este convite já foi usado.",
  expired: "Este convite venceu. Peça um novo à clínica.",
  revoked: "Este convite foi cancelado.",
  consent: "O compartilhamento com a escola não está autorizado no momento. Fale com a família ou a clínica.",
};

export async function acceptInvitationAction(_prev: AcceptState, form: FormData): Promise<AcceptState> {
  const parsed = schema.safeParse({ token: form.get("token") });
  if (!parsed.success) {
    return { error: REASONS.invalid };
  }
  try {
    await acceptInvitation(parsed.data.token, defaultInvitationDeps(await requestBaseUrl()));
    return { done: true };
  } catch (error) {
    if (error instanceof InvitationUnavailableError) {
      return { error: REASONS[error.reason] };
    }
    return { error: "Não foi possível aceitar o convite agora. Tente de novo em instantes." };
  }
}

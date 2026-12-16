import type { AccessContext } from "@/lib/auth/context";
import { ROLE_LABELS } from "@/lib/auth/labels";
import {
  type InvitationInput,
  InvitationUnavailableError,
  auditFailedRedemption,
  createInvitation,
  findUserIdByEmail,
  previewInvitation,
  redeemInvitation,
} from "@/lib/db/invitations";
import { FakeAuthAdmin, FakeEmailSender } from "./fakes";
import type { AuthAdmin, EmailSender } from "./ports";
import { SupabaseAuthAdmin } from "./supabase-auth-admin";

export interface InvitationDeps {
  email: EmailSender;
  auth: AuthAdmin;
  /** Public base URL, e.g. https://app.autuam.com.br */
  baseUrl: string;
}

const globalFakes = globalThis as unknown as { autuamFakeEmail?: FakeEmailSender; autuamFakeAuth?: FakeAuthAdmin };

/**
 * Real adapters when configured; fakes otherwise. No e-mail provider is chosen
 * yet, so e-mail is always the fake for now (see README pendências); in
 * production that is refused instead of silently dropping invitations.
 */
export function defaultInvitationDeps(baseUrl: string): InvitationDeps {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  const service = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (process.env.NODE_ENV === "production") {
    throw new Error("No e-mail provider configured for invitations");
  }
  globalFakes.autuamFakeEmail ??= new FakeEmailSender();
  globalFakes.autuamFakeAuth ??= new FakeAuthAdmin();
  return {
    email: globalFakes.autuamFakeEmail,
    auth: url && anon && service ? new SupabaseAuthAdmin(url, anon, service) : globalFakes.autuamFakeAuth,
    baseUrl,
  };
}

export function invitationLink(baseUrl: string, token: string): string {
  return `${baseUrl.replace(/\/$/, "")}/invite/${token}`;
}

/**
 * Issues the invitation and e-mails the link. Returns the link only when the
 * e-mail sender is the fake one, so it can be shown on screen in development.
 */
export async function sendInvitation(
  ctx: AccessContext,
  input: InvitationInput,
  clinicName: string,
  deps: InvitationDeps,
): Promise<{ invitationId: string; devLink: string | null }> {
  const { invitationId, token, expiresAt } = await createInvitation(ctx, input);
  const link = invitationLink(deps.baseUrl, token);
  await deps.email.sendInvitation({
    to: input.email,
    inviteeName: input.name,
    clinicName,
    roleLabel: ROLE_LABELS[input.role],
    link,
    expiresAt,
  });
  return { invitationId, devLink: deps.email.isFake ? link : null };
}

/** Invitee accepts: account is created or found, links are made, sign-in link is sent. */
export async function acceptInvitation(token: string, deps: InvitationDeps): Promise<{ email: string }> {
  const preview = await previewInvitation(token);
  const knownUserId = await findUserIdByEmail(preview.email);
  const authUserId = await deps.auth.ensureUser(preview.email, knownUserId);
  try {
    await redeemInvitation(token, authUserId);
  } catch (error) {
    if (error instanceof InvitationUnavailableError) {
      await auditFailedRedemption(authUserId, error.reason);
    }
    throw error;
  }
  await deps.auth.sendSignInLink(preview.email, `${deps.baseUrl.replace(/\/$/, "")}/auth/callback`);
  return { email: preview.email };
}

export { previewInvitation, InvitationUnavailableError };

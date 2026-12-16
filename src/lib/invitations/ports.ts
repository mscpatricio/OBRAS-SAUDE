/**
 * Outside services used by invitations, behind small interfaces so the flow is
 * testable and runs without keys (fake adapters), like the AI adapters.
 */

export interface InvitationEmail {
  to: string;
  inviteeName: string;
  clinicName: string;
  roleLabel: string;
  link: string;
  expiresAt: Date;
}

export interface EmailSender {
  readonly isFake: boolean;
  sendInvitation(email: InvitationEmail): Promise<void>;
}

export interface AuthAdmin {
  readonly isFake: boolean;
  /** Returns the auth user id for this e-mail, creating the account if needed. */
  ensureUser(email: string, knownUserId: string | null): Promise<string>;
  /** Sends the sign-in link so the invitee can enter right away. */
  sendSignInLink(email: string, redirectTo: string): Promise<void>;
}

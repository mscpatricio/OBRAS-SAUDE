import { randomUUID } from "node:crypto";
import type { AuthAdmin, EmailSender, InvitationEmail } from "./ports";

/** Keeps messages in memory. Never logs the link (it carries a token). */
export class FakeEmailSender implements EmailSender {
  readonly isFake = true;
  readonly outbox: InvitationEmail[] = [];

  async sendInvitation(email: InvitationEmail): Promise<void> {
    this.outbox.push(email);
  }
}

export class FakeAuthAdmin implements AuthAdmin {
  readonly isFake = true;
  readonly users = new Map<string, string>();
  readonly signInLinks: string[] = [];

  async ensureUser(email: string, knownUserId: string | null): Promise<string> {
    const key = email.toLowerCase();
    const id = knownUserId ?? this.users.get(key) ?? randomUUID();
    this.users.set(key, id);
    return id;
  }

  async sendSignInLink(email: string): Promise<void> {
    this.signInLinks.push(email.toLowerCase());
  }
}

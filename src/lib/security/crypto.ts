import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto";

/**
 * Field-level encryption for `*Enc` columns (spec section 5): AES-256-GCM.
 *
 * Stored format: `v1:<base64(iv | authTag | ciphertext)>`
 *   - iv: 12 random bytes per value (never reused)
 *   - authTag: 16 bytes; decryption fails if the value or key is wrong
 *
 * The key lives outside the database (FIELD_ENCRYPTION_KEY, 32 bytes base64).
 * Errors never include plaintext or key material.
 */

const VERSION = "v1";
const ALGORITHM = "aes-256-gcm";
const IV_LENGTH = 12;
const TAG_LENGTH = 16;
const KEY_LENGTH = 32;

export class FieldEncryptionError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "FieldEncryptionError";
  }
}

export function parseEncryptionKey(base64Key: string | undefined): Buffer {
  if (!base64Key) {
    throw new FieldEncryptionError("FIELD_ENCRYPTION_KEY is not set");
  }
  const key = Buffer.from(base64Key, "base64");
  if (key.length !== KEY_LENGTH) {
    throw new FieldEncryptionError(`FIELD_ENCRYPTION_KEY must decode to ${KEY_LENGTH} bytes`);
  }
  return key;
}

export function encryptField(plaintext: string, key: Buffer): string {
  const iv = randomBytes(IV_LENGTH);
  const cipher = createCipheriv(ALGORITHM, key, iv, { authTagLength: TAG_LENGTH });
  const ciphertext = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
  const tag = cipher.getAuthTag();
  return `${VERSION}:${Buffer.concat([iv, tag, ciphertext]).toString("base64")}`;
}

export function decryptField(stored: string, key: Buffer): string {
  const separator = stored.indexOf(":");
  const version = stored.slice(0, separator);
  if (separator === -1 || version !== VERSION) {
    throw new FieldEncryptionError("Unsupported encrypted field format");
  }
  const payload = Buffer.from(stored.slice(separator + 1), "base64");
  if (payload.length < IV_LENGTH + TAG_LENGTH) {
    throw new FieldEncryptionError("Encrypted field is truncated");
  }
  const iv = payload.subarray(0, IV_LENGTH);
  const tag = payload.subarray(IV_LENGTH, IV_LENGTH + TAG_LENGTH);
  const ciphertext = payload.subarray(IV_LENGTH + TAG_LENGTH);
  try {
    const decipher = createDecipheriv(ALGORITHM, key, iv, { authTagLength: TAG_LENGTH });
    decipher.setAuthTag(tag);
    return Buffer.concat([decipher.update(ciphertext), decipher.final()]).toString("utf8");
  } catch {
    throw new FieldEncryptionError("Could not decrypt field (wrong key or tampered value)");
  }
}

import { randomBytes } from "node:crypto";
import { describe, expect, it } from "vitest";
import {
  FieldEncryptionError,
  decryptField,
  encryptField,
  parseEncryptionKey,
} from "./crypto";

const key = randomBytes(32);

describe("field encryption (AES-256-GCM)", () => {
  it("round-trips text, including accents and emoji", () => {
    const text = "Criança chorou no recreio às 10h 😢";
    expect(decryptField(encryptField(text, key), key)).toBe(text);
  });

  it("produces a different ciphertext each time (random IV)", () => {
    expect(encryptField("mesmo texto", key)).not.toBe(encryptField("mesmo texto", key));
  });

  it("does not contain the plaintext", () => {
    const stored = encryptField("Nome Fictício", key);
    expect(stored.startsWith("v1:")).toBe(true);
    expect(stored).not.toContain("Fictício");
  });

  it("fails with the wrong key", () => {
    const stored = encryptField("segredo", key);
    expect(() => decryptField(stored, randomBytes(32))).toThrow(FieldEncryptionError);
  });

  it("fails when the value is tampered with", () => {
    const stored = encryptField("segredo", key);
    const payload = Buffer.from(stored.slice(3), "base64");
    payload[payload.length - 1] ^= 0xff;
    expect(() => decryptField(`v1:${payload.toString("base64")}`, key)).toThrow(
      FieldEncryptionError,
    );
  });

  it("rejects unknown formats", () => {
    expect(() => decryptField("texto puro", key)).toThrow(FieldEncryptionError);
  });

  it("requires a 32-byte base64 key", () => {
    expect(() => parseEncryptionKey(undefined)).toThrow(FieldEncryptionError);
    expect(() => parseEncryptionKey(randomBytes(16).toString("base64"))).toThrow(
      FieldEncryptionError,
    );
    expect(parseEncryptionKey(key.toString("base64")).equals(key)).toBe(true);
  });
});

import { headers } from "next/headers";

/** Public base URL of this request, for links sent by e-mail. */
export async function requestBaseUrl(): Promise<string> {
  const h = await headers();
  const host = h.get("x-forwarded-host") ?? h.get("host") ?? "localhost:3000";
  const proto = h.get("x-forwarded-proto") ?? (host.startsWith("localhost") ? "http" : "https");
  return `${proto}://${host}`;
}

export async function requestEvidence(): Promise<{ ipAddress: string; userAgent: string }> {
  const h = await headers();
  return {
    ipAddress: h.get("x-forwarded-for")?.split(",")[0]?.trim() || h.get("x-real-ip") || "desconhecido",
    userAgent: (h.get("user-agent") ?? "desconhecido").slice(0, 512),
  };
}

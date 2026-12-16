export const CONSENT_SCOPES = ["AI_PROCESSING", "SCHOOL_SHARING", "AUDIO_RETENTION"] as const;
export type ConsentScopeName = (typeof CONSENT_SCOPES)[number];

export const CONSENT_SCOPE_LABELS: Record<ConsentScopeName, string> = {
  AI_PROCESSING: "Uso de inteligência artificial nos registros",
  SCHOOL_SHARING: "Compartilhamento com a escola",
  AUDIO_RETENTION: "Guarda dos áudios por mais de 30 dias",
};

import type { AppRole } from "./context";

export const ROLE_LABELS: Record<AppRole, string> = {
  CLINIC_ADMIN: "Administração da clínica",
  THERAPIST: "Terapeuta",
  PARENT: "Responsável",
  TEACHER: "Professor(a)",
};

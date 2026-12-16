import { Check, X } from "lucide-react";

/** Status with icon + text, never colour alone (spec 9, accessibility). */
export function Badge({ on }: { on: boolean }) {
  return on ? (
    <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-sm text-primary">
      <Check aria-hidden="true" className="size-4" /> Autorizado
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5 text-sm">
      <X aria-hidden="true" className="size-4" /> Não autorizado
    </span>
  );
}

import { HeartHandshake } from "lucide-react";

export default function HomePage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-8 text-center">
      <HeartHandshake aria-hidden="true" className="size-12 text-primary" />
      <h1 className="text-4xl font-semibold tracking-tight">Autuam</h1>
      <p className="max-w-md text-lg text-muted-foreground">
        Cuidado compartilhado entre família, clínica e escola para crianças no
        espectro autista.
      </p>
    </main>
  );
}

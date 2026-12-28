import { Mosaic, Star } from "@/components/zellij";

export const FIELD =
  "mt-1 block w-full rounded-lg border border-border bg-card px-3 py-2.5 text-base focus:border-primary focus:outline-none";
export const SUBMIT =
  "w-full rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50";

export function AuthCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_30rem]">
      <div className="h-40 lg:h-dvh" aria-hidden="true">
        <Mosaic documents={[]} />
      </div>
      <div className="flex flex-col justify-center px-6 py-10 sm:px-12">
        <div className="mb-10 flex items-center gap-3">
          <Star size={30} color="#e3a008" />
          <p className="font-display text-2xl leading-none">Cognira</p>
          <p lang="ar" className="font-display text-2xl leading-none text-muted-foreground">بصيرة</p>
        </div>
        <h1 className="mb-6 font-display text-3xl">{title}</h1>
        {children}
      </div>
    </main>
  );
}

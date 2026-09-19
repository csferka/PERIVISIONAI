import type { ReactNode } from "react";

import { Brand, PortalLabel } from "@/components/ui/Brand";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="min-h-dvh bg-page px-4 py-4 sm:px-6 sm:py-6">
      <div className="mx-auto grid min-h-[calc(100dvh-3rem)] max-w-6xl overflow-hidden rounded-3xl border border-border bg-surface shadow-[0_24px_80px_rgb(16_32_51_/_0.1)] lg:grid-cols-[1fr_1.05fr]">
        <aside className="relative hidden overflow-hidden bg-[#102a43] p-10 text-white lg:flex lg:flex-col">
          <div aria-hidden className="absolute -right-32 -top-32 h-80 w-80 rounded-full bg-accent/35 blur-3xl" />
          <div aria-hidden className="absolute -bottom-40 -left-28 h-96 w-96 rounded-full bg-cyan-400/15 blur-3xl" />
          <div className="relative">
            <Brand inverse />
          </div>
          <div className="relative my-auto max-w-md py-12">
            <PortalLabel role="doctor" inverse />
            <h1 className="mt-6 text-4xl font-bold tracking-[-0.04em]">Muhim holatlarni oʻz vaqtida koʻring.</h1>
            <p className="mt-4 text-base leading-relaxed text-white/70">
              Bemorlar xavf holati, shikoyatlari, koʻriklari va hujjatlari shifokor uchun yagona ish maydonida.
            </p>
          </div>
          <p className="relative text-xs leading-relaxed text-white/50">Klinik qaror har doim shifokor tomonidan qabul qilinadi.</p>
        </aside>

        <div className="flex items-center justify-center px-5 py-8 sm:px-10 lg:px-14">
          <div className="w-full max-w-md">
            <div className="mb-8 flex items-center justify-between gap-4 lg:hidden">
              <Brand />
              <PortalLabel role="doctor" />
            </div>
            {children}
          </div>
        </div>
      </div>
    </main>
  );
}

import Link from "next/link";

import { Brand, PortalLabel } from "@/components/ui/Brand";

const PORTALS = [
  {
    href: "/login",
    role: "doctor" as const,
    title: "Shifokorlar uchun",
    description: "Bemorlar holati, ogohlantirishlar, koʻriklar va hujjatlarni boshqarish.",
    action: "Shifokor portaliga kirish",
    icon: "M4 19v-1a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v1M12 10a4 4 0 1 0 0-8 4 4 0 0 0 0 8M19 7v6M16 10h6",
  },
  {
    href: "/m/login",
    role: "patient" as const,
    title: "Bemorlar uchun",
    description: "Homiladorlik kuzatuvi, shikoyat yuborish va shifokor bilan xavfsiz aloqa.",
    action: "Bemor portaliga kirish",
    icon: "M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.7A4 4 0 0 1 19 11c0 5.6-7 10-7 10Z",
  },
];

export default function Home() {
  return (
    <main className="relative min-h-dvh overflow-hidden bg-page px-5 py-8 sm:px-8 sm:py-12">
      <div aria-hidden className="absolute -top-44 right-[-8rem] h-96 w-96 rounded-full bg-accent/10 blur-3xl" />
      <div aria-hidden className="absolute -bottom-52 left-[-10rem] h-[28rem] w-[28rem] rounded-full bg-cyan-200/25 blur-3xl" />
      <div className="relative mx-auto flex min-h-[calc(100dvh-6rem)] max-w-5xl flex-col">
        <Brand />

        <section className="my-auto py-12 sm:py-20">
          <div className="max-w-2xl">
            <p className="mb-3 text-sm font-bold tracking-[0.12em] text-accent uppercase">Yagona kuzatuv tizimi</p>
            <h1 className="text-4xl font-bold tracking-[-0.045em] text-ink sm:text-5xl">
              Homiladorlik davrida shifokor va bemor bir tizimda
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-ink-2 sm:text-lg">
              Oʻzingizga tegishli portalni tanlang. Har bir portal vazifangiz uchun alohida va tushunarli tashkil qilingan.
            </p>
          </div>

          <div className="mt-10 grid gap-4 md:grid-cols-2">
            {PORTALS.map((portal) => (
              <Link
                key={portal.role}
                href={portal.href}
                className="group rounded-3xl border border-border bg-surface p-6 shadow-[0_12px_40px_rgb(16_32_51_/_0.06)] hover:-translate-y-1 hover:border-accent/35 hover:shadow-[0_18px_50px_rgb(16_32_51_/_0.1)] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
              >
                <div className="flex items-start justify-between gap-4">
                  <span className="grid h-12 w-12 place-items-center rounded-2xl bg-surface-2 text-accent group-hover:bg-accent group-hover:text-white">
                    <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                      <path d={portal.icon} />
                    </svg>
                  </span>
                  <PortalLabel role={portal.role} />
                </div>
                <h2 className="mt-6 text-xl font-bold text-ink">{portal.title}</h2>
                <p className="mt-2 min-h-12 text-sm leading-relaxed text-ink-2">{portal.description}</p>
                <span className="mt-6 inline-flex items-center gap-2 text-sm font-bold text-accent">
                  {portal.action}
                  <span aria-hidden className="transition-transform group-hover:translate-x-1">→</span>
                </span>
              </Link>
            ))}
          </div>
        </section>

        <p className="text-xs leading-relaxed text-ink-muted">
          PeriVision tibbiy tashxis oʻrnini bosmaydi. Shoshilinch holatda tez tibbiy yordam xizmatiga murojaat qiling.
        </p>
      </div>
    </main>
  );
}

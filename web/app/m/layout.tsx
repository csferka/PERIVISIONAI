import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Onalik — homiladorlik kuzatuvi",
  description: "Homiladorlik davrida shifokoringiz bilan aloqa",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#fcfcfb",
};

/** Phone frame: a single centred column, also readable when opened on a laptop. */
export default function MotherLayout({ children }: { children: ReactNode }) {
  return <div className="mx-auto min-h-dvh max-w-md bg-surface shadow-[0_0_50px_rgb(16_32_51_/_0.08)]">{children}</div>;
}

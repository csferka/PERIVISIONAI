import type { Metadata } from "next";

import Providers from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "PeriVision — perinatal kuzatuv",
    template: "%s · PeriVision",
  },
  description: "Homiladorlik davrida bemor va shifokorni bogʻlaydigan perinatal kuzatuv platformasi",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="uz">
      <body className="antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

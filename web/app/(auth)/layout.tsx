import type { ReactNode } from "react";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
            Perinatal monitoring
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">Shifokor paneli</h1>
        </div>
        {children}
      </div>
    </main>
  );
}

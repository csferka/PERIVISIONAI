"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { BigButton, FormError, MField, Screen } from "@/components/mother/ui";
import { errorMessage, motherApi } from "@/lib/api";
import { saveTokens } from "@/lib/auth";
import type { TokenPair } from "@/lib/types";

export default function MotherLogin() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { data } = await motherApi.post<TokenPair>("/auth/patient/login", { email, password });
      saveTokens(data, "mother");
      router.replace("/m");
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  return (
    <Screen title="Xush kelibsiz" subtitle="Homiladorlik davrida shifokoringiz doim yoningizda.">
      <form onSubmit={submit} className="space-y-4">
        <MField label="Elektron pochta" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <MField label="Parol" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        <FormError message={error} />
        <BigButton type="submit" loading={loading}>
          Kirish
        </BigButton>
      </form>
      <p className="mt-6 text-center text-sm text-ink-2">
        Birinchi marta?{" "}
        <Link href="/m/register" className="font-semibold text-accent">
          Roʻyxatdan oʻtish
        </Link>
      </p>
    </Screen>
  );
}

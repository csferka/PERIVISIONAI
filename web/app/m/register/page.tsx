"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { BigButton, FormError, MField, Screen } from "@/components/mother/ui";
import { errorMessage, motherApi } from "@/lib/api";
import { saveTokens } from "@/lib/auth";
import type { TokenPair } from "@/lib/types";

export default function MotherRegister() {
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
      const { data } = await motherApi.post<TokenPair>("/auth/patient/register", { email, password });
      saveTokens(data, "mother");
      router.replace("/m/onboarding");
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  return (
    <Screen title="Roʻyxatdan oʻtish" subtitle="Keyingi qadamda shifokoringiz bergan kodni kiritasiz.">
      <form onSubmit={submit} className="space-y-4">
        <MField label="Elektron pochta" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <MField
          label="Parol"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          hint="Kamida 8 ta belgi"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <FormError message={error} />
        <BigButton type="submit" loading={loading}>
          Davom etish
        </BigButton>
      </form>
      <p className="mt-6 text-center text-sm text-ink-2">
        Hisobingiz bormi?{" "}
        <Link href="/m/login" className="font-semibold text-accent">
          Kirish
        </Link>
      </p>
    </Screen>
  );
}

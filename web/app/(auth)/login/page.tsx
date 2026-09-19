"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button, Card, Field } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { saveTokens } from "@/lib/auth";
import type { TokenPair } from "@/lib/types";

export default function LoginPage() {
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
      const { data } = await api.post<TokenPair>("/auth/doctor/login", { email, password });
      saveTokens(data);
      router.replace("/alerts");
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-3xl font-bold tracking-[-0.035em] text-ink">Shifokor sifatida kirish</h2>
        <p className="mt-2 text-sm leading-relaxed text-ink-2">Klinik ish maydoningizga xavfsiz kiring.</p>
      </div>
      <Card className="shadow-none">
      <form onSubmit={submit} className="space-y-4">
        <Field
          label="Elektron pochta"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Field
          label="Parol"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && (
          <p role="alert" className="text-sm text-zone-red">
            {error}
          </p>
        )}
        <Button type="submit" loading={loading} className="w-full">
          Kirish
        </Button>
        <p className="text-center text-sm text-ink-2">
          Hisobingiz yoʻqmi?{" "}
          <Link href="/register" className="font-medium text-accent hover:underline">
            Roʻyxatdan oʻtish
          </Link>
        </p>
      </form>
      </Card>
      <p className="mt-6 text-center text-sm text-ink-2">
        Siz bemormisiz?{" "}
        <Link href="/m/login" className="font-semibold text-accent hover:underline">
          Bemor portaliga oʻtish
        </Link>
      </p>
    </div>
  );
}

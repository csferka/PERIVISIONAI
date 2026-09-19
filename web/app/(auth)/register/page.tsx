"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button, Card, Field } from "@/components/ui";
import { useClinics } from "@/hooks/queries";
import { api, errorMessage } from "@/lib/api";
import { saveTokens } from "@/lib/auth";
import type { TokenPair } from "@/lib/types";

export default function RegisterPage() {
  const router = useRouter();
  const clinics = useClinics();
  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    email: "",
    password: "",
    clinic_id: "",
    specialization: "Akusher-ginekolog",
  });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));
  const selectedClinic = clinics.data?.find((clinic) => clinic.id === form.clinic_id);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { data } = await api.post<TokenPair>("/auth/doctor/register", form);
      saveTokens(data);
      router.replace("/invite-codes");
    } catch (err) {
      setError(errorMessage(err));
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-3xl font-bold tracking-[-0.035em] text-ink">Shifokor hisobini yaratish</h2>
        <p className="mt-2 text-sm leading-relaxed text-ink-2">Maʼlumotlaringiz bemorlar bilan xavfsiz ishlash uchun kerak.</p>
      </div>
      <Card className="shadow-none">
      <form onSubmit={submit} className="space-y-4">
        <Field label="F.I.Sh." required value={form.full_name} onChange={(e) => set("full_name")(e.target.value)} />
        <Field
          label="Telefon"
          type="tel"
          required
          placeholder="+998 90 123 45 67"
          hint="Shoshilinch holatda bemor shu raqamga qoʻngʻiroq qiladi"
          value={form.phone}
          onChange={(e) => set("phone")(e.target.value)}
        />
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-ink-2">Klinika</span>
          <select
            required
            value={form.clinic_id}
            onChange={(e) => set("clinic_id")(e.target.value)}
            className="min-h-11 w-full rounded-xl border border-border bg-surface px-3.5 py-2 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          >
            <option value="" disabled>
              {clinics.isLoading ? "Yuklanmoqda…" : "Klinikani tanlang"}
            </option>
            {clinics.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} — {[c.region, c.district].filter(Boolean).join(", ")}
              </option>
            ))}
          </select>
          {selectedClinic && (
            <span className="mt-1.5 block text-xs leading-relaxed text-ink-muted">
              {[selectedClinic.region, selectedClinic.district, selectedClinic.address].filter(Boolean).join(", ")}
            </span>
          )}
          {clinics.isError && <span className="mt-1 block text-xs text-zone-red">Klinikalar roʻyxati yuklanmadi</span>}
        </label>
        <Field label="Elektron pochta" type="email" required value={form.email} onChange={(e) => set("email")(e.target.value)} />
        <Field
          label="Parol"
          type="password"
          required
          minLength={8}
          hint="Kamida 8 ta belgi"
          value={form.password}
          onChange={(e) => set("password")(e.target.value)}
        />
        {error && (
          <p role="alert" className="text-sm text-zone-red">
            {error}
          </p>
        )}
        <Button type="submit" loading={loading} className="w-full">
          Roʻyxatdan oʻtish
        </Button>
        <p className="text-center text-sm text-ink-2">
          Hisobingiz bormi?{" "}
          <Link href="/login" className="font-medium text-accent hover:underline">
            Kirish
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

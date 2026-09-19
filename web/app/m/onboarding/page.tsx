"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { BigButton, FormError, MField, PatientPortalHeader, Screen } from "@/components/mother/ui";
import { cx, Loading } from "@/components/ui";
import { useHealthOptions, useMotherMe, useOnboardingStep } from "@/hooks/mother";
import { errorMessage } from "@/lib/api";
import { isLoggedIn } from "@/lib/auth";
import { firstPendingStep, REGIONS, STEPS, type Step } from "@/lib/onboarding";
import type { HealthKind, RedeemResult } from "@/lib/types";

export default function Onboarding() {
  const router = useRouter();
  const me = useMotherMe();
  const pending = me.data ? firstPendingStep(me.data) : undefined;

  useEffect(() => {
    if (!isLoggedIn("mother")) router.replace("/m/login");
    else if (pending === null) router.replace("/m/home");
  }, [pending, router]);

  if (!pending) return <Loading />;
  return <Flow start={pending} onFinish={() => router.replace("/m/home")} />;
}

/** Starts where the server says she is and is then driven only by her own steps: /auth/me
 *  refetches after each step, and re-deriving from it would skip confirmation screens. */
function Flow({ start, onFinish }: { start: Step; onFinish: () => void }) {
  const [step, setStep] = useState<Step>(start);
  const index = STEPS.indexOf(step);
  const next = () => (index === STEPS.length - 1 ? onFinish() : setStep(STEPS[index + 1]));

  return (
    <div>
      <PatientPortalHeader compact />
      <div className="flex gap-1.5 px-5 pt-5" aria-label={`Qadam ${index + 1} / ${STEPS.length}`}>
        {STEPS.map((s, i) => (
          <span key={s} className={cx("h-1.5 flex-1 rounded-full", i <= index ? "bg-accent" : "bg-surface-2")} />
        ))}
      </div>
      {step === "code" && <CodeStep onDone={next} />}
      {step === "pregnancy" && <PregnancyStep onDone={next} />}
      {step === "profile" && <ProfileStep onDone={next} />}
      {step === "health" && <HealthStep onDone={next} />}
      {step === "consent" && <ConsentStep onDone={next} />}
    </div>
  );
}

// ---------------------------------------------------------------- 1. doctor's invite code

function CodeStep({ onDone }: { onDone: () => void }) {
  const [code, setCode] = useState("");
  const redeem = useOnboardingStep<{ code: string }, RedeemResult>("post", "/patient/redeem-code");

  if (redeem.data) {
    const { doctor, clinic } = redeem.data;
    return (
      <Screen title="Shifokoringiz topildi">
        <div className="rounded-2xl border border-border p-5">
          <p className="text-lg font-semibold text-ink">{doctor.full_name}</p>
          <p className="text-sm text-ink-2">{doctor.specialization}</p>
          <p className="mt-2 text-sm text-ink-2">{clinic.name}</p>
        </div>
        <BigButton className="mt-6" onClick={onDone}>
          Davom etish
        </BigButton>
      </Screen>
    );
  }
  return (
    <Screen title="Shifokor kodi" subtitle="Shifokoringiz bergan 6 belgili kodni kiriting.">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          redeem.mutate({ code });
        }}
        className="space-y-4"
      >
        <MField
          label="Taklif kodi"
          required
          autoCapitalize="characters"
          autoComplete="off"
          maxLength={16}
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          className="min-h-14 w-full rounded-xl border border-border bg-surface px-4 text-center font-mono text-2xl tracking-[0.3em] text-ink"
        />
        <FormError message={redeem.isError ? errorMessage(redeem.error) : null} />
        <BigButton type="submit" loading={redeem.isPending}>
          Tasdiqlash
        </BigButton>
      </form>
    </Screen>
  );
}

// ---------------------------------------------------------------- 2. pregnancy

function PregnancyStep({ onDone }: { onDone: () => void }) {
  const [lmp, setLmp] = useState("");
  const [due, setDue] = useState("");
  const [number, setNumber] = useState("1");
  const save = useOnboardingStep<{ lmp_date: string; due_date?: string; pregnancy_number: number }, unknown>(
    "post",
    "/patient/pregnancy",
  );
  const computedDue = lmp ? new Date(new Date(lmp).getTime() + 280 * 86_400_000).toISOString().slice(0, 10) : "";

  function submit(e: FormEvent) {
    e.preventDefault();
    save.mutate(
      { lmp_date: lmp, pregnancy_number: Number(number), ...(due ? { due_date: due } : {}) },
      { onSuccess: onDone },
    );
  }

  return (
    <Screen title="Homiladorlik" subtitle="Bu maʼlumotlar haftalik kuzatuv uchun kerak.">
      <form onSubmit={submit} className="space-y-4">
        <MField label="Oxirgi hayz boshlangan kun" type="date" required value={lmp} onChange={(e) => setLmp(e.target.value)} />
        <MField
          label="Taxminiy tugʻish sanasi (ixtiyoriy)"
          type="date"
          value={due}
          onChange={(e) => setDue(e.target.value)}
          hint={computedDue ? `Kiritilmasa: ${computedDue}` : "Kiritilmasa, avtomatik hisoblanadi"}
        />
        <MField label="Nechanchi homiladorlik" type="number" min={1} max={20} required value={number} onChange={(e) => setNumber(e.target.value)} />
        <FormError message={save.isError ? errorMessage(save.error) : null} />
        <BigButton type="submit" loading={save.isPending}>
          Davom etish
        </BigButton>
      </form>
    </Screen>
  );
}

// ---------------------------------------------------------------- 3. profile + address

interface ProfileBody {
  full_name: string;
  phone: string;
  birth_date: string;
  region: string;
  district: string;
  mahalla: string;
  address: string;
}

function ProfileStep({ onDone }: { onDone: () => void }) {
  const [f, setF] = useState({
    full_name: "",
    phone: "",
    birth_date: "",
    region: "Xorazm viloyati",
    district: "",
    mahalla: "",
    address: "",
  });
  const set = (k: keyof typeof f) => (v: string) => setF((s) => ({ ...s, [k]: v }));
  const save = useOnboardingStep<ProfileBody, unknown>("put", "/patient/profile");

  return (
    <Screen title="Shaxsiy maʼlumotlar" subtitle="Shifokoringiz sizni aniq tanishi va zarur holatda manzilingizni bilishi uchun.">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate(f, { onSuccess: onDone });
        }}
        className="space-y-4"
      >
        <MField label="Ism-familiya" autoComplete="name" required value={f.full_name} onChange={(e) => set("full_name")(e.target.value)} />
        <MField label="Telefon" type="tel" autoComplete="tel" required placeholder="+998 90 123 45 67" value={f.phone} onChange={(e) => set("phone")(e.target.value)} />
        <MField label="Tugʻilgan sana" type="date" required value={f.birth_date} onChange={(e) => set("birth_date")(e.target.value)} />
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium text-ink-2">Viloyat</span>
          <select
            required
            value={f.region}
            onChange={(e) => set("region")(e.target.value)}
            className="min-h-12 w-full rounded-xl border border-border bg-surface px-4 text-base text-ink"
          >
            {REGIONS.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
        </label>
        <MField label="Tuman / shahar" autoComplete="address-level2" required value={f.district} onChange={(e) => set("district")(e.target.value)} />
        <MField label="Mahalla" autoComplete="address-level3" required value={f.mahalla} onChange={(e) => set("mahalla")(e.target.value)} />
        <MField
          label="Koʻcha, uy va xonadon raqami"
          autoComplete="street-address"
          required
          minLength={3}
          placeholder="Masalan: Al-Xorazmiy ko'chasi, 22-uy, 14-xonadon"
          hint="Aniq manzil faqat sizga biriktirilgan shifokorga koʻrsatiladi"
          value={f.address}
          onChange={(e) => set("address")(e.target.value)}
        />
        <FormError message={save.isError ? errorMessage(save.error) : null} />
        <BigButton type="submit" loading={save.isPending}>
          Davom etish
        </BigButton>
      </form>
    </Screen>
  );
}

// ---------------------------------------------------------------- 4. health profile

const KIND_TITLE: Record<HealthKind, string> = {
  chronic: "Surunkali kasalliklar",
  past_complication: "Oldingi homiladorlikdagi asoratlar",
  allergy: "Allergiya",
};

function HealthStep({ onDone }: { onDone: () => void }) {
  const options = useHealthOptions();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const save = useOnboardingStep<{ conditions: { kind: HealthKind; code: string }[] }, unknown>(
    "post",
    "/patient/health-conditions",
  );
  const toggle = (key: string) =>
    setPicked((s) => {
      const n = new Set(s);
      if (n.has(key)) n.delete(key);
      else n.add(key);
      return n;
    });

  function submit() {
    const conditions = [...picked].map((key) => {
      const [kind, code] = key.split(":") as [HealthKind, string];
      return { kind, code };
    });
    save.mutate({ conditions }, { onSuccess: onDone });
  }

  if (options.isPending) return <Loading />;
  return (
    <Screen title="Salomatlik" subtitle="Boʻlsa, belgilang. Boʻlmasa — shunchaki davom eting.">
      {(Object.keys(KIND_TITLE) as HealthKind[]).map((kind) => (
        <fieldset key={kind} className="mb-5">
          <legend className="mb-2 text-sm font-semibold text-ink">{KIND_TITLE[kind]}</legend>
          <div className="flex flex-wrap gap-2">
            {options.data
              ?.filter((o) => o.kind === kind)
              .map((o) => {
                const key = `${o.kind}:${o.code}`;
                const on = picked.has(key);
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggle(key)}
                    className={cx(
                      "min-h-11 rounded-full border px-4 text-sm",
                      on ? "border-accent bg-accent text-white" : "border-border bg-surface text-ink-2",
                    )}
                  >
                    {o.label_uz}
                  </button>
                );
              })}
          </div>
        </fieldset>
      ))}
      <FormError message={save.isError ? errorMessage(save.error) : null} />
      <BigButton onClick={submit} loading={save.isPending}>
        {picked.size ? "Saqlash va davom etish" : "Hech biri yoʻq — davom etish"}
      </BigButton>
    </Screen>
  );
}

// ---------------------------------------------------------------- 5. consent

function ConsentStep({ onDone }: { onDone: () => void }) {
  const [agreed, setAgreed] = useState(false);
  const save = useOnboardingStep<Record<string, never>, unknown>("post", "/patient/consent");
  return (
    <Screen title="Rozilik">
      <div className="rounded-2xl bg-surface-2 p-5 text-sm leading-relaxed text-ink-2">
        Siz yuborgan shikoyatlar va hujjatlar faqat sizning shifokoringizga koʻrsatiladi va xavfsiz
        saqlanadi. Ilova tashxis qoʻymaydi: u shifokoringizga oʻz vaqtida xabar beradi.
      </div>
      <label className="mt-5 flex min-h-12 items-center gap-3 text-base text-ink">
        <input type="checkbox" className="h-6 w-6 accent-[var(--accent)]" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
        Tibbiy maʼlumotlarimdan shu maqsadda foydalanishga roziman
      </label>
      <FormError message={save.isError ? errorMessage(save.error) : null} />
      <BigButton className="mt-5" disabled={!agreed} loading={save.isPending} onClick={() => save.mutate({}, { onSuccess: onDone })}>
        Boshlash
      </BigButton>
    </Screen>
  );
}

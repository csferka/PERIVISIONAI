"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Loading } from "@/components/ui";
import { motherApi } from "@/lib/api";
import { isLoggedIn } from "@/lib/auth";
import { firstPendingStep } from "@/lib/onboarding";
import type { PatientMe } from "@/lib/types";

/** Splash: token? → resume onboarding or open the tabs (design §4). */
export default function Splash() {
  const router = useRouter();
  useEffect(() => {
    if (!isLoggedIn("mother")) {
      router.replace("/m/login");
      return;
    }
    motherApi
      .get<PatientMe>("/auth/me")
      .then(({ data }) => router.replace(firstPendingStep(data) ? "/m/onboarding" : "/m/home"))
      .catch(() => router.replace("/m/login"));
  }, [router]);

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-2">
      <p className="text-2xl font-semibold text-ink">Onalik</p>
      <Loading label="" />
    </div>
  );
}

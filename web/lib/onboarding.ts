import type { PatientMe } from "./types";

export const STEPS = ["code", "pregnancy", "profile", "health", "consent"] as const;
export type Step = (typeof STEPS)[number];

/** Where onboarding resumes, from the server's view of what is done (design §5 flow A). */
export function firstPendingStep(me: PatientMe): Step | null {
  if (!me.onboarding.doctor_bound) return "code";
  if (!me.onboarding.pregnancy_created) return "pregnancy";
  if (!me.full_name) return "profile";
  if (!me.onboarding.consent_given) return "health";
  return null;
}

export const REGIONS = [
  "Qoraqalpogʻiston Respublikasi",
  "Andijon viloyati",
  "Buxoro viloyati",
  "Fargʻona viloyati",
  "Jizzax viloyati",
  "Xorazm viloyati",
  "Namangan viloyati",
  "Navoiy viloyati",
  "Qashqadaryo viloyati",
  "Samarqand viloyati",
  "Sirdaryo viloyati",
  "Surxondaryo viloyati",
  "Toshkent viloyati",
  "Toshkent shahri",
];

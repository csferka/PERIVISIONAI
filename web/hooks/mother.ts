"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { motherApi } from "@/lib/api";
import type {
  HealthOption,
  PatientMe,
  PregnancyHome,
  RedeemResult,
  ReportResult,
  SymptomOption,
} from "@/lib/types";

const keys = {
  me: ["m", "me"] as const,
  pregnancy: ["m", "pregnancy"] as const,
  symptoms: ["m", "symptoms"] as const,
  healthOptions: ["m", "health-options"] as const,
};

export function useMotherMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: async () => (await motherApi.get<PatientMe>("/auth/me")).data,
  });
}

export function usePregnancy(enabled = true) {
  return useQuery({
    queryKey: keys.pregnancy,
    queryFn: async () => (await motherApi.get<PregnancyHome>("/patient/pregnancy")).data,
    enabled,
  });
}

export function useSymptomList() {
  return useQuery({
    queryKey: keys.symptoms,
    queryFn: async () => (await motherApi.get<SymptomOption[]>("/symptoms")).data,
    staleTime: Infinity,
  });
}

export function useHealthOptions() {
  return useQuery({
    queryKey: keys.healthOptions,
    queryFn: async () =>
      (await motherApi.get<HealthOption[]>("/patient/health-conditions/options")).data,
    staleTime: Infinity,
  });
}

export function useSubmitReport() {
  return useMutation({
    mutationFn: async (symptomIds: string[]) =>
      (await motherApi.post<ReportResult>("/symptom-reports", { symptom_ids: symptomIds })).data,
  });
}

/** Every onboarding step refreshes /auth/me so the flow resumes at the right place. */
export function useOnboardingStep<TBody, TResult>(
  method: "post" | "put",
  path: string,
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: TBody) =>
      (method === "post"
        ? await motherApi.post<TResult>(path, body)
        : await motherApi.put<TResult>(path, body)
      ).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["m"] }),
  });
}

export type { RedeemResult };

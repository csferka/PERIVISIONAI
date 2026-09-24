"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { motherApi } from "@/lib/api";
import type {
  AiConsent,
  DocType,
  EmergencyContacts,
  HealthOption,
  MotherDocument,
  InboxItem,
  MotherAppointment,
  PatientMe,
  PregnancyHome,
  RedeemResult,
  ReportResult,
  SymptomOption,
  SymptomTranscription,
} from "@/lib/types";

const keys = {
  aiConsent: ["m", "ai-consent"] as const,
  me: ["m", "me"] as const,
  inbox: ["m", "inbox"] as const,
  documents: ["m", "documents"] as const,
  contacts: ["m", "emergency-contacts"] as const,
  pregnancy: ["m", "pregnancy"] as const,
  symptoms: ["m", "symptoms"] as const,
  healthOptions: ["m", "health-options"] as const,
};

export function useAiConsent() {
  return useQuery({
    queryKey: keys.aiConsent,
    queryFn: async () => (await motherApi.get<AiConsent>("/patient/ai-consent")).data,
  });
}

export function useSetAiConsent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (enabled: boolean) =>
      (await motherApi.put<AiConsent>("/patient/ai-consent", { enabled })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.aiConsent }),
  });
}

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
    mutationFn: async ({ symptomIds, patientNote }: { symptomIds: string[]; patientNote: string }) =>
      (await motherApi.post<ReportResult>("/symptom-reports", {
        symptom_ids: symptomIds,
        patient_note: patientNote.trim() || null,
      })).data,
  });
}

export function useTranscribeSymptoms() {
  return useMutation({
    mutationFn: async (audio: Blob) => {
      const form = new FormData();
      const extension = audio.type.includes("m4a") ? "m4a"
        : audio.type.includes("mp4") ? "mp4"
        : audio.type.includes("mpeg") ? "mp3"
        : audio.type.includes("wav") ? "wav"
        : audio.type.includes("ogg") ? "ogg" : "webm";
      form.append("file", audio, `shikoyat.${extension}`);
      return (await motherApi.upload<SymptomTranscription>("/symptom-reports/transcribe", form)).data;
    },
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

/** Her messages; refreshed every 15 s like the doctor's inbox (design §12: polling). */
export function useInbox() {
  return useQuery({
    queryKey: keys.inbox,
    queryFn: async () => {
      const res = await motherApi.get<InboxItem[]>("/notifications");
      return { items: res.data, unread: (res.meta.unread as number | undefined) ?? 0 };
    },
    refetchInterval: 15_000,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => motherApi.post<null>(`/notifications/${id}/read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.inbox }),
  });
}

export function useAnswerAppointment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, confirm }: { id: string; confirm: boolean }) =>
      (await motherApi.post<MotherAppointment>(`/appointments/${id}/${confirm ? "confirm" : "decline"}`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.inbox }),
  });
}

/** Polls every 3 s while OCR is still working on something, otherwise stays quiet. */
export function useDocuments() {
  return useQuery({
    queryKey: keys.documents,
    queryFn: async () => (await motherApi.get<MotherDocument[]>("/documents")).data,
    refetchInterval: (q) =>
      q.state.data?.some((d) => d.ocr_status === "pending" || d.ocr_status === "processing") ? 3_000 : false,
  });
}

export function useUploadDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ file, docType }: { file: Blob; docType: DocType }) => {
      const form = new FormData();
      form.append("file", file, "document.jpg");
      form.append("doc_type", docType);
      return (await motherApi.upload<MotherDocument>("/documents", form)).data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.documents }),
  });
}

const CONTACTS_CACHE = "pzm.m.emergency-contacts";

function cachedContacts(): EmergencyContacts | undefined {
  try {
    const raw = window.localStorage.getItem(CONTACTS_CACHE);
    return raw ? (JSON.parse(raw) as EmergencyContacts) : undefined;
  } catch {
    return undefined;
  }
}

/** Emergency numbers, remembered on the phone so the sheet still works with no internet. */
export function useEmergencyContacts() {
  return useQuery({
    queryKey: keys.contacts,
    queryFn: async () => {
      const data = (await motherApi.get<EmergencyContacts>("/patient/emergency-contacts")).data;
      try {
        window.localStorage.setItem(CONTACTS_CACHE, JSON.stringify(data));
      } catch {
        // storage blocked: the live copy still works while online
      }
      return data;
    },
    initialData: typeof window === "undefined" ? undefined : cachedContacts,
    initialDataUpdatedAt: 0, // always refresh from the server, but show the cached copy at once
    staleTime: 60_000,
  });
}

export type { RedeemResult };

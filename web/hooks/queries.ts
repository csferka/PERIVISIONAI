"use client";

// All server state lives in TanStack Query (design §12: "the server is the state").

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type {
  ActionType,
  ActionView,
  Alert,
  AppointmentView,
  AlertsMeta,
  AlertStatus,
  CheckupInput,
  CheckupResult,
  Clinic,
  DocumentComparison,
  DoctorMe,
  InviteCode,
  PatientDetail,
  PatientRow,
  PatientsMeta,
  Projection,
  SymptomOption,
  TimelineEntry,
  Zone,
  ZonePoint,
} from "@/lib/types";

/** Design §12: the inbox refetches every 15 seconds — simple and never breaks on stage. */
export const POLL_MS = 15_000;

export const keys = {
  me: ["me"] as const,
  alerts: (status: AlertStatus | "open") => ["alerts", status] as const,
  patients: (zone: Zone | "all") => ["patients", zone] as const,
  patient: (id: string) => ["patient", id] as const,
  timeline: (id: string) => ["patient", id, "timeline"] as const,
  history: (id: string) => ["patient", id, "history"] as const,
  projection: (id: string) => ["patient", id, "projection"] as const,
  inviteCodes: ["invite-codes"] as const,
  symptoms: ["symptoms"] as const,
  clinics: ["clinics"] as const,
};

export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: async () => (await api.get<DoctorMe>("/auth/me")).data });
}

export function useAlerts(status: AlertStatus | "open" = "open") {
  return useQuery({
    queryKey: keys.alerts(status),
    queryFn: async () => {
      const query = status === "open" ? "" : `?status=${status}`;
      const res = await api.get<Alert[]>(`/doctor/alerts${query}`);
      return { alerts: res.data, meta: res.meta as unknown as AlertsMeta };
    },
    refetchInterval: POLL_MS,
  });
}

export function useMarkAlert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: "seen" | "handle" }) =>
      api.post<Alert>(`/doctor/alerts/${id}/${action}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["alerts"] }),
  });
}

export function usePatients(zone: Zone | "all") {
  return useQuery({
    queryKey: keys.patients(zone),
    queryFn: async () => {
      const res = await api.get<PatientRow[]>(`/doctor/patients${zone === "all" ? "" : `?zone=${zone}`}`);
      return { patients: res.data, meta: res.meta as unknown as PatientsMeta };
    },
    refetchInterval: POLL_MS,
  });
}

export function usePatient(id: string) {
  return useQuery({
    queryKey: keys.patient(id),
    queryFn: async () => (await api.get<PatientDetail>(`/doctor/patients/${id}`)).data,
    refetchInterval: POLL_MS,
  });
}

export function useTimeline(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.timeline(id),
    queryFn: async () => (await api.get<TimelineEntry[]>(`/doctor/patients/${id}/timeline`)).data,
    enabled,
    refetchInterval: POLL_MS,
  });
}

export function useZoneHistory(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.history(id),
    queryFn: async () => (await api.get<ZonePoint[]>(`/doctor/patients/${id}/zone-history`)).data,
    enabled,
    refetchInterval: POLL_MS,
  });
}

export function useProjection(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.projection(id),
    queryFn: async () => (await api.get<Projection>(`/doctor/patients/${id}/projection`)).data,
    enabled,
  });
}

export function useRecordCheckup(patientId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: CheckupInput) =>
      (await api.post<CheckupResult>(`/doctor/patients/${patientId}/checkups`, input)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["patient", patientId] });
      qc.invalidateQueries({ queryKey: ["patients"] });
      qc.invalidateQueries({ queryKey: ["alerts"] });
    },
  });
}

export function useInviteCodes() {
  return useQuery({
    queryKey: keys.inviteCodes,
    queryFn: async () => (await api.get<InviteCode[]>("/doctor/invite-codes")).data,
  });
}

export function useCreateInviteCode() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.post<InviteCode>("/doctor/invite-codes")).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.inviteCodes }),
  });
}

/** Symptom code → Uzbek label, for describing fired rules. */
export function useSymptomLabels() {
  return useQuery({
    queryKey: keys.symptoms,
    queryFn: async () => (await api.get<SymptomOption[]>("/symptoms")).data,
    staleTime: Infinity,
    select: (rows) => Object.fromEntries(rows.map((s) => [s.code, s.label_uz])),
  });
}

export function useClinics() {
  return useQuery({
    queryKey: keys.clinics,
    queryFn: async () => (await api.get<Clinic[]>("/clinics")).data,
    staleTime: Infinity,
  });
}

function useInvalidatePatient(patientId: string) {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["patient", patientId] });
    qc.invalidateQueries({ queryKey: ["patients"] });
    qc.invalidateQueries({ queryKey: ["alerts"] });
  };
}

export function useSendAction(patientId: string) {
  const invalidate = useInvalidatePatient(patientId);
  return useMutation({
    mutationFn: async (body: { action_type: ActionType; message_uz: string }) =>
      (await api.post<ActionView>(`/doctor/patients/${patientId}/actions`, body)).data,
    onSuccess: invalidate,
  });
}

export function useProposeAppointment(patientId: string) {
  const invalidate = useInvalidatePatient(patientId);
  return useMutation({
    mutationFn: async (scheduledFor: string) =>
      (await api.post<AppointmentView>(`/doctor/patients/${patientId}/appointments`, { scheduled_for: scheduledFor }))
        .data,
    onSuccess: invalidate,
  });
}

export function useDocumentComparison(patientId: string) {
  return useQuery({
    queryKey: ["patient", patientId, "documents-compare"],
    queryFn: async () =>
      (await api.get<DocumentComparison>(`/doctor/patients/${patientId}/documents/compare`)).data,
  });
}

export function useReviewDocuments(patientId: string) {
  const invalidate = useInvalidatePatient(patientId);
  return useMutation({
    mutationFn: async () =>
      (await api.post<{ reviewed: number }>(`/doctor/patients/${patientId}/documents/review`)).data,
    onSuccess: invalidate,
  });
}

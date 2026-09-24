// Mirrors backend/app/schemas/*. Keep in sync when an API shape changes.

export type Zone = "green" | "yellow" | "red";
export type AlertStatus = "new" | "seen" | "handled";
export type AlertKind =
  | "zone_red"
  | "zone_yellow"
  | "scoring_failed"
  | "appointment_declined"
  | "documents_uploaded"
  | "report_note";
export type ZoneSource = "initial" | "symptom_report" | "checkup";
export type UrineProtein = "negative" | "trace" | "1+" | "2+" | "3+";
export type FetalPosition = "cephalic" | "breech" | "transverse" | "unknown";

export interface Envelope<T> {
  data: T | null;
  error: { code: string; message: string; details?: unknown } | null;
  meta: Record<string, unknown>;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
  role: "patient" | "doctor";
}

export interface DoctorMe {
  role: "doctor";
  id: string;
  email: string;
  full_name: string;
  phone: string;
  specialization: string | null;
  clinic_id: string;
}

export interface Clinic {
  id: string;
  name: string;
  region: string;
  district: string | null;
  address: string | null;
  emergency_phone?: string | null;
}

/** Stored in zone_event.triggered_rules; `code`/`stage`/`zone` always present. */
export interface FiredRule {
  code: string;
  stage: "red_flag" | "score" | "clinical" | "safety";
  zone: Zone;
  [detail: string]: unknown;
}

export interface Alert {
  id: string;
  kind: AlertKind;
  status: AlertStatus;
  created_at: string;
  seen_at: string | null;
  handled_at: string | null;
  patient: { id: string; full_name: string | null };
  week: number | null;
  current_zone: Zone | null;
  zone: Zone | null;
  symptoms: string[];
  rules: FiredRule[];
  explanation_uz: string | null;
  patient_note: string | null;
  appointment_at: string | null;
  new_documents: number | null;
}

export interface AlertsMeta {
  unhandled: number;
  total: number;
}

export interface PatientRow {
  id: string;
  full_name: string | null;
  phone: string | null;
  week: number | null;
  day: number | null;
  zone: Zone | null;
  zone_updated_at: string | null;
  last_report_at: string | null;
  last_checkup_at: string | null;
  next_appointment_at: string | null;
}

export interface PatientsMeta {
  counts: Record<Zone, number>;
  total: number;
}

export interface CheckupView {
  id: string;
  performed_at: string;
  week: number;
  bp_systolic: number | null;
  bp_diastolic: number | null;
  pulse: number | null;
  weight_kg: number | null;
  fundal_height_cm: number | null;
  fetal_heart_rate: number | null;
  fetal_position: FetalPosition | null;
  hemoglobin: number | null;
  urine_protein: UrineProtein | null;
  blood_glucose: number | null;
  notes: string | null;
}

export interface PatientDetail {
  id: string;
  full_name: string | null;
  email: string;
  phone: string | null;
  birth_date: string | null;
  age: number | null;
  region: string | null;
  district: string | null;
  mahalla: string | null;
  address: string | null;
  consent_at: string | null;
  ai_processing_allowed: boolean;
  clinic_name: string;
  health_conditions: { kind: string; code: string; label_uz: string; note: string | null }[];
  pregnancy: {
    id: string;
    pregnancy_number: number;
    lmp_date: string;
    due_date: string;
    week: number;
    day: number;
    zone: Zone;
    zone_updated_at: string;
  } | null;
  latest_checkup: CheckupView | null;
  next_appointment_at: string | null;
  open_alerts: number;
  documents: {
    id: string;
    doc_type: string;
    uploaded_at: string;
    reviewed_at: string | null;
    is_handwritten: boolean | null;
    ocr_status: string;
    extracted_values: Record<string, unknown> | null;
  }[];
  appointments: AppointmentView[];
  recent_actions: ActionView[];
}

export type ActionType = "come_in" | "repeat_test" | "rest";
export type AppointmentStatus = "proposed" | "confirmed" | "declined" | "done";

export interface ActionView {
  id: string;
  action_type: ActionType;
  message_uz: string;
  alert_id: string | null;
  created_at: string;
}

export interface AppointmentView {
  id: string;
  scheduled_for: string;
  status: AppointmentStatus;
  proposed_at: string;
  responded_at: string | null;
}

export interface TimelineEntry {
  id: string;
  submitted_at: string;
  week: number;
  symptoms: string[];
  symptom_codes: string[];
  zone: Zone | null;
  score: number | null;
  red_flag: boolean;
  patient_note: string | null;
}

export interface SymptomTranscription {
  text: string;
  suggested_symptom_ids: string[];
}

export interface AiConsent {
  enabled: boolean;
  consent_at: string | null;
  revoked_at: string | null;
}

export interface DocumentAnswer {
  answer: string;
  sources: { number: number; id: string; doc_type: DocType; uploaded_at: string }[];
}

export interface DocumentTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ZonePoint {
  at: string;
  week: number;
  zone: Zone;
  from_zone: Zone | null;
  source: ZoneSource;
  score: number | null;
  rules: string[];
  explanation_uz: string | null;
}

export interface CheckupInput {
  bp_systolic?: number;
  bp_diastolic?: number;
  pulse?: number;
  weight_kg?: number;
  fundal_height_cm?: number;
  fetal_heart_rate?: number;
  fetal_position?: FetalPosition;
  hemoglobin?: number;
  urine_protein?: UrineProtein;
  blood_glucose?: number;
  notes?: string;
}

export interface CheckupResult {
  checkup_id: string;
  previous_zone: Zone;
  zone: Zone;
  changed: boolean;
  scoring_failed: boolean;
  zone_event_id: string | null;
  rules: FiredRule[];
}

export interface InviteCode {
  id: string;
  code: string;
  created_at: string;
  expires_at: string;
  used_at: string | null;
  status: "unused" | "used" | "expired";
  used_by: { id: string; full_name: string | null } | null;
}

export interface SymptomOption {
  id: string;
  code: string;
  label_uz: string;
  emoji: string | null;
  urgent_section: boolean;
}

// ---------------------------------------------------------------- mother app (no zones here)

export interface DoctorPublic {
  id: string;
  full_name: string;
  phone: string;
  specialization: string | null;
}

export interface PatientMe {
  role: "patient";
  id: string;
  email: string;
  full_name: string | null;
  onboarding: { doctor_bound: boolean; pregnancy_created: boolean; consent_given: boolean };
}

export interface PregnancyHome {
  id: string;
  lmp_date: string;
  due_date: string;
  pregnancy_number: number;
  week: number;
  day: number;
  progress: number;
  doctor: DoctorPublic;
  clinic: Clinic;
}

export interface RedeemResult {
  doctor: DoctorPublic;
  clinic: Clinic;
}

export type HealthKind = "chronic" | "past_complication" | "allergy";

export interface HealthOption {
  kind: HealthKind;
  code: string;
  label_uz: string;
}

/** POST /symptom-reports response — identical for every report: no zone, score or urgency. */
export interface ReportResult {
  report_id: string;
  title_uz: string;
  message_uz: string;
  instructions_uz: string[];
}

/** Always available from any screen, independent of reports. */
export interface EmergencyContacts {
  clinic_name: string;
  clinic_phone: string | null;
  doctor_name: string;
  doctor_phone: string;
  ambulance: string;
}

// ---------------------------------------------------------------- projection (design D10)

export interface ProjectedPoint {
  week: number;
  value: number;
  low: number;
  high: number;
  zone: Zone | null;
}

export interface Crossing {
  zone: Zone;
  threshold: number;
  threshold_label: string;
  week: number;
}

export interface SeriesProjection {
  metric: string;
  label_uz: string;
  unit: string;
  measured: { week: number; value: number }[];
  projectable: boolean;
  reason: string | null;
  slope_per_week: number | null;
  projection: ProjectedPoint[];
  crossings: Crossing[];
  thresholds: { zone: Zone; value: number; label: string }[];
}

export interface Projection {
  current_week: number;
  horizon_weeks: number;
  series: SeriesProjection[];
  headline: Crossing | null;
  headline_metric: string | null;
}

export interface MotherAppointment {
  id: string;
  scheduled_for: string;
  status: AppointmentStatus;
  doctor_name: string;
  clinic_name: string;
}

export interface InboxItem {
  id: string;
  kind: "advice" | "doctor_action" | "appointment_proposal";
  title_uz: string;
  body_uz: string;
  created_at: string;
  read_at: string | null;
  appointment: MotherAppointment | null;
}

export type DocType = "booklet" | "lab" | "utt";
export type OcrStatus = "stored" | "pending" | "processing" | "done" | "skipped_handwritten" | "failed";

export interface ExtractedValue {
  value: number;
  unit: string;
  source_line: string;
}

export interface MotherDocument {
  id: string;
  doc_type: DocType;
  uploaded_at: string;
  reviewed_at: string | null;
  is_handwritten: boolean | null;
  ocr_status: OcrStatus;
  extracted_values: Record<string, ExtractedValue> | null;
}

export interface ReviewDocument {
  id: string;
  doc_type: DocType;
  uploaded_at: string;
  reviewed_at: string | null;
}

export interface VisitDocuments {
  started_at: string;
  documents: ReviewDocument[];
}

export interface DocumentComparison {
  current: VisitDocuments | null;
  previous: VisitDocuments | null;
  unreviewed: number;
}

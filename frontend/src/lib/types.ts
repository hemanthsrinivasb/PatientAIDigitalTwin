import type { Place } from "@/lib/avatar/body";

export type Role = "PATIENT" | "DOCTOR" | "NURSE" | "CARE_COORDINATOR" | "CAREGIVER" | "PHARMACIST" | "ADMIN";
export interface Me {
  user_id: number; email: string; role: Role; first_name: string; last_name: string;
  patient_id: number | null; provider_id: number | null; specialty: string | null;
  verified: boolean; permissions: string[]; mfa_enabled: boolean;
}
export interface Paged<T> { items: T[]; total: number; limit: number; offset: number }
export interface Source { kind: string; label: string | null; id: number | null; date: string | null }
export interface Confidence { level: "HIGH" | "MEDIUM" | "LOW"; score: number; reasons: string[] }
export interface Item {
  id: string; fact_id: number | null; name: string; details: Record<string, string | null>; verified: boolean;
  observed_on: string | null; quote: string | null; source: Source; status?: string; confidence?: Confidence;
}
export interface Point { date: string | null; value: number; outside: "high" | "low" | null; range: [number, number] | null; verified: boolean; source: Source }
export interface Series { name: string; unit: string; points: Point[]; latest: Point; change: number | null }
export interface Conflict { key: string; kind: string; severity: string; title: string; options: { text: string; source: string }[] }
export interface Gap { severity: "HIGH" | "MEDIUM" | "LOW"; title: string; detail: string | null; basis: string }
export interface Profile {
  patient_id: number; mrn: string; first_name: string; last_name: string; gender: string | null; blood_group: string | null;
  phone: string | null; marital_status: string | null; date_of_birth: string | null; age: number | null; medical_history: string | null;
  allergies_text: string | null; emergency_contact_name: string | null; emergency_contact_phone: string | null;
}
export interface Consultation { consultation_id: number; date: string; doctor: string; diagnosis: string | null; symptoms: string | null; notes: string | null }
export interface Medicine { medicine: string; dosage: string; frequency: string; duration_days: number | null; instructions?: string | null }
export interface Prescription { prescription_id: number; issued_date: string; doctor: string | null; items: Medicine[] }
export interface Referral {
  referral_id: number; patient_id: number; patient: string; reason: string; priority: string; status: string; created_at: string;
  specialty: string | null; to: string | null; from: string | null; clinical_summary: string | null; to_provider_id: number | null;
  direction?: "INCOMING" | "OUTGOING"; consent?: boolean; events?: { status: string; note: string | null; by: string; at: string }[];
}
export interface Followup { followup_id: number; date: string; remarks: string | null; status: string; doctor?: string | null; patient?: string; patient_id?: number }
export interface Twin {
  profile: Profile; allergies: Item[]; diagnoses: Item[]; medications: Item[]; labs: Series[]; vitals: Series[]; blood_pressure: Item[];
  findings: Item[]; history: Item[]; consultations: Consultation[]; prescriptions: Prescription[]; referrals: Referral[]; followups: Followup[];
  care_plans: { care_plan_id: number; title: string; goal: string; status: string; created_at: string }[];
  resolved: Resolved[]; conflicts: Conflict[]; care_gaps: Gap[]; unverified_count: number; document_count: number;
}
export interface Extracted {
  extraction_id: number; category: string; label: string; index: number; name: string; values: Record<string, string>;
  quote: string | null; status: string; document_id: number; document_name: string; confidence: Confidence;
}
export interface Doc {
  document_id: number; patient_id: number; type: string; file_name: string; mime_type: string; size: number; uploaded_at: string;
  uploaded_by: string | null; description: string | null; document_date: string | null;
  processing: { status: string; error: string | null; result: Record<string, string | number> | null } | null;
}
export interface DocDetail extends Doc {
  versions: { version: number; modified_at: string }[]; extracted: Extracted[];
  text: { page_start: number | null; page_end: number | null; section: string | null; text: string }[];
}
export interface Appointment {
  appointment_id: number; patient_id: number; patient: string; provider_id: number; doctor: string; specialty: string | null;
  date: string; reason: string | null; status: string; consent: boolean; needs_rebooking: boolean;
}
export interface PatientRow { patient_id: number; mrn: string; name: string; gender: string | null; age: number | null; blood_group: string | null; allergies: string | null; next_visit: string | null }
export interface ProviderRow { provider_id: number; name: string; specialty: string | null; specialty_id: number; years_of_experience: number | null }
export interface Note {
  note_id: number; patient_id: number; source: string; content: Partial<Record<"subjective" | "objective" | "assessment" | "plan", string>>;
  transcript: string | null; status: string; detail: string | null; doctor: string | null; created_at: string; signed_at: string | null; has_audio: boolean;
}
export interface Draft {
  draft_id: number; patient_id: number; patient: string | null; items: Medicine[]; status: string; warnings: Record<string, string[]>;
  needs_override: boolean; created_by: string | null; from_note: boolean; created_at: string;
}
export interface ChatSource { ref: string; title: string; type: string; date: string | null; document_name: string | null; document_id: number | null; pages: string | null; section: string | null; excerpt: string; found_by?: "both" | "keywords" | "meaning" | "topic" | null }
export interface ChatMessage {
  message_id: number; role: "user" | "assistant"; content: string; status?: string; generated_by?: string | null; warnings?: string[];
  sources?: ChatSource[]; urgent?: string | null;
}
export interface Resolved extends Item { category: string; resolved_on: string | null }
export type Standing = "NEW" | "BETTER" | "WORSE" | "CHANGED" | "SAME";
export interface Changes {
  since: string | null; doctor: string | null; documents: { document_id: number; name: string; date: string }[];
  results: { name: string; unit: string; latest: Point | null; previous: Point | null; text?: string; old_text?: string | null; status: Standing }[];
  medicines: { name: string; dosage: string | null; status: "NEW" | "ENDED"; date: string | null; verified?: boolean }[];
  problems: { name: string; status: "NEW" | "RESOLVED"; date: string | null; verified: boolean }[];
}
export interface Triage {
  places?: Place[]; analysis_id: number; emergency: boolean; red_flags: string[]; message: string; symptoms?: string; created_at?: string;
  recommendations: { specialty: string; specialty_id?: number; rationale: string; strength: string }[];
}

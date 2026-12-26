"use client";
import { CalendarPlus, MapPin } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { SourceLine } from "./bits";
import { placeMarkers } from "./body";
import { MedicineRows } from "./care";
import { ChangeList } from "./changes";
import { Gaps } from "./twin";
import { Human } from "@/components/human";
import { Badge, Button, buttonClass, Empty, Field, Input, Load, Modal, Notice, PageHead, Pager, Section, Select, Tabs, Textarea, toneOf } from "@/components/ui";
import { api } from "@/lib/api";
import { type Place, placeName } from "@/lib/avatar/body";
import { day, isoDay, moment, words } from "@/lib/format";
import { useHandoff } from "@/lib/handoff";
import { useAction, useCan, useGet, useMe } from "@/lib/session";
import type { Appointment, Changes, Conflict, Consultation, Gap, Medicine, Paged, Point, Profile, ProviderRow } from "@/lib/types";

function SlotPicker({ providerId, date, setDate, time, setTime }: { providerId: number; date: string; setDate: (d: string) => void; time: string; setTime: (t: string) => void }) {
  const slots = useGet<{ works: boolean; slots: string[] }>(date ? `/directory/providers/${providerId}/slots?day=${date}` : null);
  const join = useAction(() => api("/waitlist", "POST", { provider_id: providerId, day: date }), "You are on the waitlist. We tell you when a time opens.");
  return (
    <div className="space-y-4"><Field label="Day"><Input type="date" required min={isoDay(1)} max={isoDay(90)} value={date} onChange={(e) => { setDate(e.target.value); setTime(""); }} /></Field>
      {date && <Load query={slots} rows={1}>{(s) => !s.works ? <p className="text-muted">The doctor does not work on this day. Choose another.</p> : s.slots.length ? <fieldset><legend className="mb-2 font-semibold">Time</legend><div className="flex flex-wrap gap-2">{s.slots.map((t) => <button type="button" key={t} aria-pressed={time === t} onClick={() => setTime(t)} className="min-h-11 rounded-lg border border-line px-4 font-semibold tabular-nums hover:border-haem aria-pressed:border-haem aria-pressed:bg-action aria-pressed:text-white">{t}</button>)}</div></fieldset>
        : <div><p className="mb-2 text-muted">This day is full.</p><Button small variant="quiet" busy={join.isPending} onClick={() => join.mutate()}>Join the waitlist</Button></div>}</Load>}</div>
  );
}
function Booking({ specialty, onClose }: { specialty?: string; onClose: () => void }) {
  const all = useGet<{ id: number; name: string }[]>("/directory/specialties"), [kind, setKind] = useState(specialty ?? ""), [doctor, setDoctor] = useState(""), [date, setDate] = useState(""), [time, setTime] = useState(""), [reason, setReason] = useState(""), [consent, setConsent] = useState(false);
  const doctors = useGet<ProviderRow[]>(kind ? `/directory/providers?specialty_id=${kind}` : null);
  useHandoff("reason", setReason); useHandoff("doctor", setDoctor);
  const book = useAction(() => api("/appointments", "POST", { provider_id: +doctor, day: date, time, reason, consent }), "Request sent. The doctor confirms it.");
  return (
    <Modal open onClose={onClose} title="Book an appointment"><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); book.mutate(undefined, { onSuccess: onClose }); }}>
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Specialty"><Select required value={kind} onChange={(e) => { setKind(e.target.value); setDoctor(""); }}><option value="">Choose</option>{all.data?.map((s) => <option key={s.id} value={s.id}>{words(s.name)}</option>)}</Select></Field>
        <Field label="Doctor" hint={kind && doctors.data?.length === 0 ? "No doctor of this specialty yet." : undefined}><Select required disabled={!doctors.data?.length} value={doctor} onChange={(e) => { setDoctor(e.target.value); setTime(""); }}><option value="">Choose</option>{doctors.data?.map((d) => <option key={d.provider_id} value={d.provider_id}>{d.name}{d.years_of_experience !== null && `, ${d.years_of_experience} years of experience`}</option>)}</Select></Field></div>
      {doctor && <SlotPicker providerId={+doctor} {...{ date, setDate, time, setTime }} />}
      <Field label="What is it about?"><Textarea required maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      <label className="flex gap-3 rounded-lg bg-glass p-3"><input type="checkbox" required checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 size-5 accent-haem" /><span>I agree that this doctor may see my health record. I can withdraw this at any time under Consent.</span></label>
      <Button type="submit" busy={book.isPending} disabled={!time || !consent}>Request appointment</Button></form></Modal>
  );
}
function Reschedule({ a, onClose }: { a: Appointment; onClose: () => void }) {
  const [date, setDate] = useState(""), [time, setTime] = useState("");
  const move = useAction(() => api(`/appointments/${a.appointment_id}/reschedule`, "POST", { day: date, time }), "New time requested. The doctor confirms it.");
  return <Modal open onClose={onClose} title={`Move your visit with ${a.doctor}`}><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); move.mutate(undefined, { onSuccess: onClose }); }}><SlotPicker providerId={a.provider_id} {...{ date, setDate, time, setTime }} /><Button type="submit" disabled={!time} busy={move.isPending}>Request new time</Button></form></Modal>;
}
export function AppointmentRow({ a }: { a: Appointment }) {
  const me = useMe(), router = useRouter(), can = useCan(), [moving, setMoving] = useState(false), [sure, setSure] = useState(false);
  const decide = useAction((status: string) => api(`/appointments/${a.appointment_id}/decision`, "POST", { status }), "Answer sent to the patient");
  const cancel = useAction(() => api(`/appointments/${a.appointment_id}/cancel`, "POST"), "Appointment cancelled");
  const start = useAction(() => api(`/consultations/start/${a.appointment_id}`, "POST"));
  const future = new Date(a.date) > new Date(), changeable = future && ["PENDING", "APPROVED"].includes(a.status);
  return (
    <li className="flex flex-wrap items-center justify-between gap-4 py-4 first:pt-0">
      <div className="flex gap-5"><div className="w-28 shrink-0 leading-tight"><b className="wide block text-3xl leading-none tabular-nums">{new Date(a.date).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false })}</b><span className="mt-1.5 block text-sm text-muted">{day(a.date)}</span></div>
        <div>{me.role === "PATIENT" ? <p className="font-semibold">{a.doctor}</p> : a.consent && ["APPROVED", "CONSULTING", "COMPLETED"].includes(a.status) ? <Link href={`/app/patients/${a.patient_id}`} className="font-semibold text-haem hover:underline">{a.patient}</Link> : <p className="font-semibold">{a.patient}</p>}
          <p className="text-muted">{me.role === "DOCTOR" ? a.reason ?? "Consent withdrawn, details hidden" : `${me.role === "PATIENT" ? words(a.specialty) : a.doctor}. ${a.reason ?? ""}`}</p>{a.needs_rebooking && <p className="font-semibold text-warn">The doctor&apos;s hours changed. Please choose a new time.</p>}</div></div>
      <div className="flex flex-wrap items-center gap-2"><Badge tone={toneOf(a.status)}>{a.status === "CONSULTING" ? "In consultation" : words(a.status)}</Badge>
        {me.role === "PATIENT" && changeable && <><Button small variant="quiet" onClick={() => setMoving(true)}>Move</Button>{sure ? <Button small variant="danger" busy={cancel.isPending} onClick={() => cancel.mutate()}>Yes, cancel it</Button> : <Button small variant="ghost" onClick={() => setSure(true)}>Cancel visit</Button>}</>}
        {can("appointment.manage") && a.status === "PENDING" && <>{future && a.consent && <Button small busy={decide.isPending} onClick={() => decide.mutate("APPROVED")}>Accept</Button>}<Button small variant="danger" busy={decide.isPending} onClick={() => decide.mutate("REJECTED")}>Decline</Button></>}
        {can("consultation.manage") && ["APPROVED", "CONSULTING"].includes(a.status) && a.consent && <Button small busy={start.isPending} onClick={() => start.mutate(undefined, { onSuccess: () => router.push(`/app/consultation/${a.appointment_id}?patient=${a.patient_id}`) })}>{a.status === "CONSULTING" ? "Continue visit" : "Start visit"}</Button>}</div>
      {moving && <Reschedule a={a} onClose={() => setMoving(false)} />}
    </li>
  );
}
function Availability({ onClose }: { onClose: () => void }) {
  type Hours = { days: number[]; slots: string[]; leave: string[]; all_slots: string[] };
  const query = useGet<Hours>("/providers/me/availability"), [draft, setDraft] = useState<Hours | null>(null), [leave, setLeave] = useState("");
  const save = useAction((h: Hours) => api<{ conflicting_appointments: number }>("/providers/me/availability", "PUT", { days: h.days, slots: h.slots, leave: h.leave }), (r) => r.conflicting_appointments ? `Saved. ${r.conflicting_appointments} booked visits no longer fit; those patients are asked to rebook.` : "Hours saved");
  const flip = <T,>(list: T[], v: T) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  return <Modal open onClose={onClose} title="Your hours"><Load query={query}>{(data) => { const h = draft ?? data; return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save.mutate(h, { onSuccess: onClose }); }}>
      {([["Days", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((l, i) => [i, l]), "days"], ["Times", h.all_slots.map((s) => [s, s]), "slots"]] as const).map(([title, options, key]) => <fieldset key={key}><legend className="mb-2 font-semibold">{title}</legend><div className="flex flex-wrap gap-2">{options.map(([v, l]) => <button key={v} type="button" aria-pressed={(h[key] as unknown[]).includes(v)} onClick={() => setDraft({ ...h, [key]: flip(h[key] as unknown[], v) })} className="min-h-11 rounded-lg border border-line px-3 font-semibold aria-pressed:bg-action aria-pressed:text-white">{l}</button>)}</div></fieldset>)}
      <div className="flex items-end gap-2"><Field label="Add a day off" className="grow"><Input type="date" min={isoDay()} value={leave} onChange={(e) => setLeave(e.target.value)} /></Field><Button variant="quiet" disabled={!leave} onClick={() => { setDraft({ ...h, leave: [...new Set([...h.leave, leave])] }); setLeave(""); }}>Add</Button></div>
      {h.leave.length > 0 && <ul className="flex flex-wrap gap-2">{h.leave.map((d) => <li key={d}><Button small variant="quiet" onClick={() => setDraft({ ...h, leave: h.leave.filter((x) => x !== d) })} aria-label={`Remove ${day(d)}`}>{day(d)} ✕</Button></li>)}</ul>}
      <Button type="submit" busy={save.isPending} disabled={!h.days.length || !h.slots.length}>Save hours</Button></form>); }}</Load></Modal>;
}
export function Appointments() {
  const me = useMe(), asked = useSearchParams().get("specialty") ?? undefined, [view, setView] = useState<"upcoming" | "all">("upcoming"), [offset, setOffset] = useState(0), [open, setOpen] = useState(!!asked && me.role === "PATIENT");
  const query = useGet<Paged<Appointment>>(`/appointments?limit=15&offset=${offset}${view === "upcoming" ? "&upcoming=true&status=PENDING,APPROVED,CONSULTING" : ""}`);
  const waiting = useGet<{ waitlist_id: number; day: string; doctor: string }[]>(me.role === "PATIENT" ? "/waitlist" : null);
  const leave = useAction((id: number) => api(`/waitlist/${id}`, "DELETE"), "Removed from the waitlist");
  return <>
    <PageHead title="Appointments">{me.role === "PATIENT" && <Link href="/app/nearby" className={buttonClass("quiet")}><MapPin className="size-4" />Nearby doctors</Link>}{me.role === "PATIENT" && <Button onClick={() => setOpen(true)}><CalendarPlus className="size-4" />Book an appointment</Button>}{me.role === "DOCTOR" && me.verified && <Button variant="quiet" onClick={() => setOpen(true)}>Set your hours</Button>}</PageHead>
    <Tabs label="Show" value={view} onChange={(v) => { setView(v); setOffset(0); }} options={[["upcoming", "Upcoming"], ["all", "All"]]} />
    <Section><Load query={query}>{(p) => p.items.length ? <><ul className="divide-y divide-line">{p.items.map((a) => <AppointmentRow key={a.appointment_id} a={a} />)}</ul><Pager page={p} onChange={setOffset} /></> : <Empty>{view === "upcoming" ? "No upcoming appointments." : "No appointments yet."}</Empty>}</Load></Section>
    {!!waiting.data?.length && <Section plain title="Waitlist" className="mt-8"><ul className="divide-y divide-line">{waiting.data.map((w) => <li key={w.waitlist_id} className="flex items-center justify-between py-2"><span>{w.doctor}, {day(w.day)}</span><Button small variant="ghost" onClick={() => leave.mutate(w.waitlist_id)}>Leave waitlist</Button></li>)}</ul></Section>}
    {open && (me.role === "PATIENT" ? <Booking specialty={asked} onClose={() => setOpen(false)} /> : <Availability onClose={() => setOpen(false)} />)}
  </>;
}

interface Brief { patient: Profile; reason: string | null; allergies: Line[]; medications: Line[]; diagnoses: Line[]; labs: { name: string; unit: string; latest: Point; change: number | null }[]; previous: Consultation[]; recent: string[]; conflicts: Conflict[]; care_gaps: Gap[]; changes: Changes; symptom_checks: Check[] }
interface Check { analysis_id: number; symptoms: string; at: string; places: Place[]; emergency: boolean }
interface Line { text: string; source: string; verified: boolean }
/** What the patient marked on the body and wrote before coming. */
function Checks({ checks, patient }: { checks: Check[]; patient: Profile }) {
  const [selected, setSelected] = useState<string | null>(null);
  // The newest mark of each place: checks come newest first.
  const seen = new Set<string>(), places = checks.flatMap((c) => c.places).filter((p) => { const key = placeName(p); return seen.has(key) ? false : seen.add(key); });
  return <div><h3 className="mb-2">What the patient marked and described</h3>
    <div className="grid gap-4 sm:grid-cols-[12rem_1fr]">{places.length > 0 && <Human age={patient.age} gender={patient.gender} markers={placeMarkers(places)} selected={selected} onSelect={(id) => setSelected(id === selected ? null : id)} dark scan="survey" className="stage h-80 overflow-hidden rounded-2xl" />}
      <ul className="space-y-3">{checks.map((c) => <li key={c.analysis_id} className="unverified rounded-md px-3 py-2">{c.places.length > 0 && <p className="font-semibold">{c.places.map((p) => `${placeName(p)}, ${p.severity.toLowerCase()}`).join("; ").replace(/^./, (x) => x.toUpperCase())}</p>}{c.symptoms && <p>{c.symptoms}</p>}<p className="text-sm text-muted">Reported by the patient or care team, {moment(c.at)}</p>{c.emergency && <Badge tone="danger">Emergency advice was shown</Badge>}</li>)}</ul></div></div>;
}
export function BriefView({ patientId, appointmentId }: { patientId: number; appointmentId?: number }) {
  const query = useGet<Brief>(`/patients/${patientId}/brief${appointmentId ? `?appointment_id=${appointmentId}` : ""}`);
  const lines = (list: Line[], none: string) => list.length ? <ul className="space-y-1.5">{list.map((l, i) => <li key={i} className={`rounded-md px-3 py-1.5 ${l.verified ? "bg-glass" : "unverified"}`}>{l.text}<span className="block text-sm text-muted">{l.source}</span></li>)}</ul> : <p className="text-muted">{none}</p>;
  return <Load query={query} rows={6}>{(b) => (
    <div className="space-y-5">
      <div><h2 className="text-xl">{b.patient.first_name} {b.patient.last_name}</h2><p className="text-muted">{[b.patient.age && `${b.patient.age} years`, words(b.patient.gender), b.patient.mrn].filter(Boolean).join(", ")}</p>{b.reason && <p className="mt-2"><b>Reason for visit:</b> {b.reason}</p>}</div>
      <div><h3 className="mb-2">What changed</h3><ChangeList changes={b.changes} /></div>
      {b.symptom_checks.length > 0 && <Checks checks={b.symptom_checks} patient={b.patient} />}
      <div><h3 className="mb-2">Allergies</h3>{lines(b.allergies, "None recorded. Ask the patient.")}</div>
      {b.conflicts.length > 0 && <Notice tone="eosin" title="Records that disagree">{b.conflicts.map((c) => <p key={c.key}>{c.title}</p>)}</Notice>}
      <div><h3 className="mb-2">Current medicines</h3>{lines(b.medications, "None recorded.")}</div>
      <div><h3 className="mb-2">Latest results</h3>{b.labs.length ? <ul className="divide-y divide-line">{b.labs.map((l) => <li key={l.name + l.unit} className="flex justify-between gap-3 py-2"><span>{l.name}<br /><SourceLine source={l.latest.source} when={l.latest.date} /></span><span className={`text-right font-semibold ${l.latest.outside ? "text-eosin-text" : ""}`}>{l.latest.value} {l.unit}{l.latest.outside && <span className="block text-sm">{l.latest.outside === "high" ? "Above" : "Below"} range</span>}</span></li>)}</ul> : <p className="text-muted">None recorded.</p>}</div>
      <div><h3 className="mb-2">Diagnoses</h3>{lines(b.diagnoses, "None recorded.")}</div>
      {b.recent.length > 0 && <div><h3 className="mb-2">Follow-ups and other news</h3><ul className="list-disc pl-5">{b.recent.map((r) => <li key={r}>{r}</li>)}</ul></div>}
      <div><h3 className="mb-2">What needs attention</h3><Gaps gaps={b.care_gaps} /></div>
    </div>)}</Load>;
}
export function Workbench({ appointmentId }: { appointmentId: number }) {
  const patientId = Number(useSearchParams().get("patient")), router = useRouter();
  const [symptoms, setSymptoms] = useState([{ symptom_name: "", severity: "", duration: 1 }]), [diagnosis, setDiagnosis] = useState(""), [notes, setNotes] = useState(""), [medicines, setMedicines] = useState<Medicine[]>([]), [followup, setFollowup] = useState({ date: "", remarks: "" });
  const finish = useAction(() => api<{ prescription_draft_id: number | null }>(`/consultations/${appointmentId}/complete`, "POST", { diagnosis, notes, symptoms: symptoms.filter((s) => s.symptom_name.trim()), medications: medicines, followups: followup.date ? [followup] : [] }), (r) => r.prescription_draft_id ? "Visit completed. Approve the prescription draft to issue it." : "Visit completed");
  const leave = useAction(() => api(`/consultations/${appointmentId}/leave`, "POST"));
  if (!patientId) return <Notice>Open this visit from Appointments.</Notice>;
  return <>
    <PageHead title="Visit"><Button variant="quiet" busy={leave.isPending} onClick={() => leave.mutate(undefined, { onSuccess: () => router.push("/app/appointments") })}>Leave without saving</Button></PageHead>
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
      <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); finish.mutate(undefined, { onSuccess: (r) => router.push(r.prescription_draft_id ? "/app/prescriptions" : `/app/patients/${patientId}`) }); }}>
        <Section title="Symptoms"><div className="space-y-3">{symptoms.map((s, i) => { const set = (c: object) => setSymptoms(symptoms.map((x, k) => (k === i ? { ...x, ...c } : x))); return <div key={i} className="grid gap-3 sm:grid-cols-[1fr_9rem_6rem]"><Field label="Symptom"><Input value={s.symptom_name} onChange={(e) => set({ symptom_name: e.target.value })} /></Field><Field label="Severity"><Select value={s.severity} onChange={(e) => set({ severity: e.target.value })}><option value="">Not stated</option><option>Mild</option><option>Moderate</option><option>Severe</option></Select></Field><Field label="Days"><Input type="number" min={0} value={s.duration} onChange={(e) => set({ duration: +e.target.value })} /></Field></div>; })}</div><Button small variant="quiet" className="mt-3" onClick={() => setSymptoms([...symptoms, { symptom_name: "", severity: "", duration: 1 }])}>Add symptom</Button></Section>
        <Section title="Assessment"><div className="space-y-4"><Field label="Diagnosis"><Input required maxLength={1000} value={diagnosis} onChange={(e) => setDiagnosis(e.target.value)} /></Field><Field label="Notes"><Textarea className="min-h-36" value={notes} onChange={(e) => setNotes(e.target.value)} /></Field></div></Section>
        <Section title="Medicines"><p className="mb-3 text-muted">These become a prescription draft that you approve in the next step.</p><MedicineRows items={medicines} onChange={setMedicines} /></Section>
        <Section title="Follow-up"><div className="grid gap-4 sm:grid-cols-2"><Field label="Date (optional)"><Input type="date" min={isoDay()} value={followup.date} onChange={(e) => setFollowup({ ...followup, date: e.target.value })} /></Field><Field label="Remarks"><Input value={followup.remarks} onChange={(e) => setFollowup({ ...followup, remarks: e.target.value })} /></Field></div></Section>
        <Button type="submit" busy={finish.isPending}>Complete visit</Button>
      </form>
      <Section title="Briefing" className="lg:sticky lg:top-16 lg:max-h-[calc(100dvh-5rem)] lg:overflow-y-auto"><BriefView patientId={patientId} appointmentId={appointmentId} /></Section>
    </div></>;
}

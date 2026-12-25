"use client";
import clsx from "clsx";
import { MapPin, Mic, Plus, ShoppingBag, Square, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BodyMarker } from "./body";
import { useToast } from "@/components/toast";
import { Badge, Button, buttonClass, Empty, Field, Input, Load, Modal, Notice, Pager, Section, Select, Textarea, toneOf } from "@/components/ui";
import { api, upload } from "@/lib/api";
import { type Place, placeName } from "@/lib/avatar/body";
import { ageFrom } from "@/lib/avatar/person";
import { day, isoDay, moment, words } from "@/lib/format";
import { put } from "@/lib/handoff";
import { renew, useAction, useCan, useGet, useMe } from "@/lib/session";
import type { Draft, Followup, Medicine, Note, Paged, Prescription, ProviderRow, Referral, Triage, Twin } from "@/lib/types";

// ---- prescriptions ----
const BLANK: Medicine = { medicine: "", dosage: "", frequency: "", duration_days: 7, instructions: "" };
export function MedicineRows({ items, onChange }: { items: Medicine[]; onChange: (items: Medicine[]) => void }) {
  const set = (i: number, change: Partial<Medicine>) => onChange(items.map((m, k) => (k === i ? { ...m, ...change } : m)));
  return (
    <div className="space-y-3">
      {items.map((m, i) => (
        <fieldset key={i} className="grid gap-3 rounded-lg bg-glass p-3 sm:grid-cols-2"><legend className="sr-only">Medicine {i + 1}</legend>
          <Field label="Medicine"><Input required value={m.medicine} onChange={(e) => set(i, { medicine: e.target.value })} /></Field>
          <Field label="Dose, with unit"><Input required placeholder="500 mg" value={m.dosage} onChange={(e) => set(i, { dosage: e.target.value })} /></Field>
          <Field label="How often"><Input required placeholder="Twice daily" value={m.frequency} onChange={(e) => set(i, { frequency: e.target.value })} /></Field>
          <Field label="Days"><Input required type="number" min={1} max={365} value={m.duration_days ?? ""} onChange={(e) => set(i, { duration_days: e.target.value ? +e.target.value : null })} /></Field>
          <Field label="Instructions (optional)" className="sm:col-span-2"><Input value={m.instructions ?? ""} onChange={(e) => set(i, { instructions: e.target.value })} /></Field>
          <Button small variant="ghost" className="w-fit" onClick={() => onChange(items.filter((_, k) => k !== i))}><Trash2 className="size-4" />Remove</Button>
        </fieldset>
      ))}
      <Button small variant="quiet" onClick={() => onChange([...items, { ...BLANK }])}><Plus className="size-4" />Add medicine</Button>
    </div>
  );
}
function DraftForm({ patientId, draft, onClose }: { patientId: number; draft?: Draft; onClose: () => void }) {
  const me = useMe(), [items, setItems] = useState<Medicine[]>(draft?.items ?? [{ ...BLANK }]), [doctor, setDoctor] = useState("");
  const doctors = useGet<ProviderRow[]>(me.role === "NURSE" && !draft ? `/patients/${patientId}/care-team` : null);
  const save = useAction(() => {
    const body = { items, ...(doctor && { provider_id: +doctor }) };
    return draft ? api(`/prescription-drafts/${draft.draft_id}`, "PUT", body) : api(`/patients/${patientId}/prescription-drafts`, "POST", body);
  }, "Draft saved. Nothing is issued until a doctor approves it.");
  return (
    <Modal open wide onClose={onClose} title={draft ? "Edit draft" : "Draft a prescription"} description="A draft is not a prescription.">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined, { onSuccess: onClose }); }}>
        {me.role === "NURSE" && !draft && <Field label="Doctor who approves it"><Select required value={doctor} onChange={(e) => setDoctor(e.target.value)}><option value="">Choose</option>{doctors.data?.map((d) => <option key={d.provider_id} value={d.provider_id}>{d.name}</option>)}</Select></Field>}
        <MedicineRows items={items} onChange={setItems} /><Button type="submit" busy={save.isPending} disabled={!items.length}>Save draft</Button>
      </form>
    </Modal>
  );
}
function DraftCard({ draft }: { draft: Draft }) {
  const can = useCan(), [edit, setEdit] = useState(false), [deciding, setDeciding] = useState<"approve" | "reject" | null>(null), [reason, setReason] = useState("");
  const decide = useAction(() => api(`/prescription-drafts/${draft.draft_id}/${deciding}`, "POST", deciding === "approve" ? { override_reason: reason || null } : { reason }), deciding === "approve" ? "Prescription issued" : "Draft declined");
  const complete = draft.items.every((i) => i.dosage && i.frequency && i.duration_days);
  return (
    <li className="rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap justify-between gap-2"><h3 className="text-lg">{draft.patient}</h3><span className="text-sm text-muted">{draft.from_note ? "From a dictated note" : `Prepared by ${draft.created_by?.toLowerCase()}`}, {moment(draft.created_at)}</span></div>
      <ul className="my-3 space-y-2">{draft.items.map((m, i) => <li key={i} className="unverified rounded-lg px-3.5 py-2.5"><b>{m.medicine}</b> {m.dosage}, {m.frequency || "how often is missing"}, {m.duration_days ? `${m.duration_days} days` : "duration is missing"}{m.instructions && `. ${m.instructions}`}{draft.warnings[i]?.map((w) => <p key={w} className="mt-1 font-semibold text-danger">{w}</p>)}</li>)}</ul>
      <div className="flex flex-wrap gap-2">
        {can("prescription.approve") && <Button small disabled={!complete} onClick={() => { setReason(""); setDeciding("approve"); }}>Approve and issue</Button>}
        <Button small variant="quiet" onClick={() => setEdit(true)}>Edit</Button><Button small variant="danger" onClick={() => { setReason(""); setDeciding("reject"); }}>Decline</Button>
      </div>
      {edit && <DraftForm patientId={draft.patient_id} draft={draft} onClose={() => setEdit(false)} />}
      <Modal open={deciding !== null} onClose={() => setDeciding(null)} title={deciding === "approve" ? "Issue this prescription?" : "Decline this draft?"} description={deciding === "approve" ? "It becomes part of the record and the patient is told." : undefined}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); decide.mutate(undefined, { onSuccess: () => setDeciding(null) }); }}>
          {deciding === "approve" && draft.needs_override && <Notice tone="danger" title="Safety warnings">{Object.values(draft.warnings).flat().map((w) => <p key={w}>{w}</p>)}</Notice>}
          {deciding === "approve" && <p className="text-muted">The check covers recorded allergies and duplicates only. It does not check interactions.</p>}
          {(deciding === "reject" || draft.needs_override) && <Field label={deciding === "reject" ? "Reason" : "Why you are continuing"}><Textarea required value={reason} onChange={(e) => setReason(e.target.value)} /></Field>}
          <Button type="submit" busy={decide.isPending} variant={deciding === "reject" ? "danger" : "primary"}>{deciding === "approve" ? "Approve and issue" : "Decline draft"}</Button>
        </form>
      </Modal>
    </li>
  );
}
export function Drafts({ patientId }: { patientId?: number }) {
  const query = useGet<Draft[]>(`/prescription-drafts${patientId ? `?patient_id=${patientId}` : ""}`), [adding, setAdding] = useState(false);
  return (
    <div className="space-y-4">{patientId && <Button onClick={() => setAdding(true)}><Plus className="size-4" />Draft a prescription</Button>}
      <Load query={query}>{(list) => list.length ? <ul className="space-y-4">{list.map((d) => <DraftCard key={d.draft_id} draft={d} />)}</ul> : <Empty>No drafts are waiting for approval.</Empty>}</Load>
      {adding && patientId && <DraftForm patientId={patientId} onClose={() => setAdding(false)} />}</div>
  );
}
export function Prescriptions({ patientId }: { patientId: number }) {
  const can = useCan(), query = useGet<Prescription[]>(`/patients/${patientId}/prescriptions`);
  return (
    <div className="space-y-6">{can("prescription.draft") && <Drafts patientId={patientId} />}
      <Section title="Issued prescriptions" action={can("medicines.order") && <Link href="/app/medicines" className={buttonClass("primary", true)}><ShoppingBag className="size-4" />Order medicines</Link>}><Load query={query}>{(list) => list.length ? <ul className="divide-y divide-line">{list.map((p) => (
        <li key={p.prescription_id} className="py-4 first:pt-0"><p className="text-muted">{day(p.issued_date)}, {p.doctor}</p><ul className="mt-2 space-y-2">{p.items.map((m, i) => <li key={i} className="rounded-lg border border-line border-l-[3px] border-l-haem px-3.5 py-2.5"><b>{m.medicine} {m.dosage}</b><br />{m.frequency}, for {m.duration_days} days{m.instructions && `. ${m.instructions}`}</li>)}</ul></li>))}</ul> : <Empty>No prescriptions yet. They appear here once your doctor issues one.</Empty>}</Load></Section></div>
  );
}

// ---- notes and dictation ----
const PARTS = [["subjective", "What the patient says"], ["objective", "What was observed"], ["assessment", "Assessment"], ["plan", "Plan"]] as const;
function Dictation({ patientId, onClose }: { patientId: number; onClose: () => void }) {
  const [recording, setRecording] = useState(false), [audio, setAudio] = useState<{ blob: Blob; name: string } | null>(null), [text, setText] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState(""), [url, setUrl] = useState("");
  const recorder = useRef<MediaRecorder | null>(null), queries = useQueryClient(), toast = useToast();
  useEffect(() => { if (!audio) return; const u = URL.createObjectURL(audio.blob); setUrl(u); return () => URL.revokeObjectURL(u); }, [audio]);
  useEffect(() => () => recorder.current?.stream.getTracks().forEach((t) => t.stop()), []);
  async function record() {
    setError("");
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      const parts: Blob[] = [], r = recorder.current = new MediaRecorder(media);
      r.ondataavailable = (e) => parts.push(e.data);
      r.onstop = () => { media.getTracks().forEach((t) => t.stop()); setAudio({ blob: new Blob(parts, { type: r.mimeType }), name: r.mimeType.includes("mp4") ? "dictation.m4a" : "dictation.webm" }); };
      r.start(); setRecording(true);
    } catch { setError("The microphone is not available. Allow it in your browser, or upload a file or type instead."); }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    const form = new FormData(); if (audio) form.set("audio", audio.blob, audio.name); if (text.trim()) form.set("transcript", text);
    try { await upload(`/patients/${patientId}/notes/voice`, form, () => {}); renew(queries); toast("Preparing your draft"); onClose(); } catch (x) { setError((x as Error).message); setBusy(false); }
  }
  return (
    <Modal open onClose={onClose} title="Dictate a note" description="Meridian arranges what you say into a draft. You check and sign it.">
      <form onSubmit={submit} className="space-y-4">{error && <Notice tone="danger">{error}</Notice>}
        <div className="flex flex-wrap items-center gap-3">{recording ? <Button variant="danger" onClick={() => { recorder.current?.stop(); setRecording(false); }}><Square className="size-4" />Stop recording</Button> : <Button variant="quiet" onClick={record}><Mic className="size-4" />{audio ? "Record again" : "Record"}</Button>}{recording && <span role="status" className="breathe font-semibold text-danger">Recording</span>}
          <label className="cursor-pointer font-semibold text-haem underline">or upload audio<input type="file" className="sr-only" accept=".webm,.wav,.mp3,.m4a,.ogg" onChange={(e) => { const f = e.target.files?.[0]; if (f) setAudio({ blob: f, name: f.name }); }} /></label></div>
        {url && !recording && <audio controls src={url} className="w-full" />}
        <Field label="Or type what you would say" hint="With a transcript, no speech service is needed."><Textarea value={text} onChange={(e) => setText(e.target.value)} className="min-h-32" /></Field>
        <Button type="submit" busy={busy} disabled={recording || (!audio && !text.trim())}>Prepare draft</Button></form>
    </Modal>
  );
}
function NoteCard({ note }: { note: Note }) {
  const can = useCan(), mine = can("consultation.manage"), [content, setContent] = useState(note.content), [transcript, setTranscript] = useState(note.transcript ?? ""), [sure, setSure] = useState(false);
  const changed = JSON.stringify(content) !== JSON.stringify(note.content);
  const save = useAction(() => api(`/notes/${note.note_id}`, "PUT", content), "Draft saved");
  const sign = useAction(async () => { if (changed) await api(`/notes/${note.note_id}`, "PUT", content); await api(`/notes/${note.note_id}/sign`, "POST"); }, "Note signed");
  const send = useAction(() => api(`/notes/${note.note_id}/transcript`, "PUT", { transcript }), "Preparing your draft");
  const drug = useAction(() => api(`/notes/${note.note_id}/prescription-draft`, "POST"), "Prescription draft created. Review it under Prescriptions.");
  return (
    <li className={clsx("rounded-xl bg-surface p-5", note.status === "SIGNED" ? "border border-line" : "unverified")}>
      <div className="mb-3 flex flex-wrap justify-between gap-2"><p className="text-muted">{note.doctor}, {moment(note.signed_at ?? note.created_at)}</p><Badge tone={toneOf(note.status)}>{words(note.status)}</Badge></div>
      {note.status === "PROCESSING" && <p role="status" className="breathe">Preparing the draft</p>}
      {note.status === "NEEDS_TRANSCRIPT" && <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}><Notice>{note.detail}</Notice><Field label="Transcript"><Textarea required value={transcript} onChange={(e) => setTranscript(e.target.value)} /></Field><Button type="submit" busy={send.isPending}>Prepare draft</Button></form>}
      {note.status === "SIGNED" && <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">{PARTS.map(([k, label]) => note.content[k] && <div key={k}><dt className="font-semibold">{label}</dt><dd className="whitespace-pre-line">{note.content[k]}</dd></div>)}</dl>}
      {note.status === "DRAFT" && mine && <div className="space-y-4">{note.detail && <p className="text-sm text-muted">{note.detail}</p>}
        <div className="grid gap-4 sm:grid-cols-2">{PARTS.map(([k, label]) => <Field key={k} label={label}><Textarea value={content[k] ?? ""} onChange={(e) => setContent({ ...content, [k]: e.target.value })} /></Field>)}</div>
        {note.transcript && <details><summary className="font-semibold text-haem">What was dictated</summary><p className="mt-2 whitespace-pre-line rounded-lg bg-glass p-3">{note.transcript}</p></details>}
        <div className="flex flex-wrap gap-2">{sure ? <Button busy={sign.isPending} onClick={() => sign.mutate()}>Yes, sign this note</Button> : <Button onClick={() => setSure(true)}>Sign note</Button>}<Button variant="quiet" disabled={!changed} busy={save.isPending} onClick={() => save.mutate()}>Save draft</Button><Button variant="quiet" disabled={changed} busy={drug.isPending} onClick={() => drug.mutate()}>Draft prescription from plan</Button></div>{sure && <p className="text-sm text-muted">A signed note cannot be edited, and the patient can read it.</p>}</div>}
    </li>
  );
}
export function Notes({ patientId }: { patientId: number }) {
  const can = useCan(), [open, setOpen] = useState(false);
  const query = useGet<Note[]>(`/patients/${patientId}/notes`, { refetchInterval: (l) => (l?.some((n) => n.status === "PROCESSING") ? 1500 : false) });
  const blank = useAction(() => api(`/patients/${patientId}/notes`, "POST", { content: {} }), "Empty draft created");
  return (
    <div className="space-y-4">{can("consultation.manage") && <div className="flex flex-wrap gap-2"><Button onClick={() => setOpen(true)}><Mic className="size-4" />Dictate a note</Button><Button variant="quiet" busy={blank.isPending} onClick={() => blank.mutate()}>Write a note</Button></div>}
      <Load query={query}>{(list) => list.length ? <ul className="space-y-4">{list.map((n) => <NoteCard key={`${n.note_id}${n.status}`} note={n} />)}</ul> : <Empty>No clinical notes yet.</Empty>}</Load>{open && <Dictation patientId={patientId} onClose={() => setOpen(false)} />}</div>
  );
}

// ---- specialists and referrals ----
function ReferralForm({ patientId, specialty, reason, onClose }: { patientId: number; specialty?: number; reason?: string; onClose: () => void }) {
  const all = useGet<{ id: number; name: string }[]>("/directory/specialties"), [chosen, setChosen] = useState(specialty ? String(specialty) : ""), me = useMe();
  const doctors = useGet<ProviderRow[]>(chosen ? `/directory/providers?specialty_id=${chosen}` : null);
  const save = useAction((f: FormData) => api(`/patients/${patientId}/referrals`, "POST", { specialty_id: +chosen, to_provider_id: Number(f.get("to")) || null, reason: f.get("reason"), priority: f.get("priority"), clinical_summary: f.get("summary") || null }), "Referral created");
  return (
    <Modal open onClose={onClose} title="Refer to a specialist" description="The specialist sees the record only after the patient allows it.">
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate(new FormData(e.currentTarget), { onSuccess: onClose }); }}>
        <Field label="Specialty"><Select required value={chosen} onChange={(e) => setChosen(e.target.value)}><option value="">Choose</option>{all.data?.map((s) => <option key={s.id} value={s.id}>{words(s.name)}</option>)}</Select></Field>
        <Field label="Doctor (optional)"><Select name="to" disabled={!chosen}><option value="">Decide later</option>{doctors.data?.filter((d) => d.provider_id !== me.provider_id).map((d) => <option key={d.provider_id} value={d.provider_id}>{d.name}</option>)}</Select></Field>
        <Field label="Priority" className="sm:col-span-2"><Select name="priority" defaultValue="MEDIUM">{["LOW", "MEDIUM", "HIGH", "URGENT"].map((p) => <option key={p} value={p}>{words(p)}</option>)}</Select></Field>
        <Field label="Reason" className="sm:col-span-2"><Textarea name="reason" required defaultValue={reason} /></Field><Field label="Clinical summary (optional)" className="sm:col-span-2"><Textarea name="summary" /></Field>
        <Button type="submit" busy={save.isPending} className="sm:col-span-2">Create referral</Button></form>
    </Modal>
  );
}
export function Symptoms({ patientId }: { patientId: number }) {
  const can = useCan(), me = useMe(), [text, setText] = useState(""), [result, setResult] = useState<Triage | null>(null), [refer, setRefer] = useState<number | null>(null);
  const past = useGet<Triage[]>(`/patients/${patientId}/symptom-analysis`);
  const mine = me.patient_id === patientId, [places, setPlaces] = useState<Place[]>([]), answer = useRef<HTMLDivElement>(null);
  // A clinician's figure takes age and gender from the twin if it is already loaded: this tab must not count as opening it.
  const own = useGet<{ date_of_birth?: string | null; gender?: string | null }>(mine ? "/users/me/profile" : null), other = useQuery<Twin>({ queryKey: [`/patients/${patientId}/twin`], enabled: false }).data?.profile;
  const run = useAction(() => api<Triage>(`/patients/${patientId}/symptom-analysis`, "POST", { symptoms: text.trim(), places: places.map(({ region, side, severity, bone, at }) => ({ region, side, severity, bone, at })) }));
  useEffect(() => { if (result) answer.current?.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }, [result]);
  const reason = [places.map((p) => `${placeName(p)} (${p.severity.toLowerCase()})`).join(", "), text.trim()].filter(Boolean).join(". ").slice(0, 1000), whole = reason && reason[0].toUpperCase() + reason.slice(1);
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[1fr_1.1fr]">
      <Section title="Where does it hurt?">{mine && !own.data ? <div className="h-[30rem]" /> : <BodyMarker age={mine ? ageFrom(own.data?.date_of_birth) : other?.age} gender={mine ? own.data?.gender : other?.gender} own={mine} places={places} onChange={setPlaces} />}</Section>
      <div className="space-y-5">
      <Section title={me.patient_id === patientId ? "What are you feeling?" : "Symptoms"}>
        <form onSubmit={(e) => { e.preventDefault(); run.mutate(undefined, { onSuccess: setResult }); }}><Field label={places.length ? "Describe the symptoms (optional)" : "Describe the symptoms"} hint="Say what, where and for how long."><Textarea required={!places.length} minLength={5} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} /></Field><Button type="submit" busy={run.isPending} className="mt-4">Suggest a specialty</Button></form>
        <div ref={answer} aria-live="polite" className="mt-6">{result?.emergency && <Notice tone="danger" title="Get emergency help now">{result.message}<p>Noticed: {result.red_flags.join(", ")}.</p></Notice>}
          {result && !result.emergency && <><ol className="space-y-3">{result.recommendations.map((r) => <li key={r.specialty} className="drop-in rounded-lg border border-line p-4"><div className="flex justify-between gap-2"><h3 className="text-lg">{words(r.specialty)}</h3><Badge tone={r.strength === "STRONG" ? "ok" : "plain"}>{words(r.strength)} match</Badge></div><p className="mt-1">{r.rationale}</p>
            <div className="mt-3">{can("referral.create") ? <Button small onClick={() => setRefer(r.specialty_id ?? 0)}>Create referral</Button> : me.role === "PATIENT" && <div className="flex flex-wrap items-center gap-x-5 gap-y-1"><Link href={`/app/appointments?specialty=${r.specialty_id}`} onClick={() => put("reason", whole)} className="font-semibold text-haem underline">Book an appointment</Link><Link href={`/app/nearby?specialty=${r.specialty_id}`} className="inline-flex items-center gap-1 font-semibold text-haem underline"><MapPin className="size-4" aria-hidden />Find nearby</Link></div>}</div></li>)}</ol><p className="mt-3 text-muted">{result.message}</p></>}</div>
      </Section>
      <Section title="Earlier checks"><Load query={past}>{(l) => l.length ? <ul className="divide-y divide-line">{l.map((a) => <li key={a.analysis_id} className="py-3 first:pt-0">{!!a.places?.length && <p className="font-semibold">Marked: {a.places.map((p) => `${placeName(p)}, ${p.severity.toLowerCase()}`).join("; ")}</p>}{a.symptoms && <p>{a.symptoms}</p>}<p className="text-sm text-muted">{moment(a.created_at)}: {a.emergency ? "emergency advice shown" : a.recommendations.map((r) => words(r.specialty)).join(", ")}</p></li>)}</ul> : <Empty>None yet.</Empty>}</Load></Section></div>
      {refer !== null && <ReferralForm patientId={patientId} specialty={refer} reason={whole} onClose={() => setRefer(null)} />}
    </div>
  );
}
function ReferralCard({ r }: { r: Referral }) {
  const me = useMe(), can = useCan(), [note, setNote] = useState("");
  const update = useAction((status: string) => api(`/referrals/${r.referral_id}`, "PATCH", { status, note: note || null }), "Referral updated");
  const allow = useAction(() => api("/consents", "POST", { provider_id: r.to_provider_id, days: 90 }), "Access allowed for 90 days");
  const receiving = me.provider_id !== null && r.direction === "INCOMING", open = ["PENDING", "ACCEPTED"].includes(r.status);
  return (
    <li className="rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap justify-between gap-2"><h3 className="text-lg">{me.role === "PATIENT" ? words(r.specialty) : `${r.patient}, ${words(r.specialty).toLowerCase()}`}</h3><span className="flex gap-2">{["HIGH", "URGENT"].includes(r.priority) && <Badge tone="eosin">{words(r.priority)} priority</Badge>}<Badge tone={toneOf(r.status)}>{words(r.status)}</Badge></span></div>
      <p className="mt-1">{r.reason}</p><p className="text-sm text-muted">From {r.from ?? "a clinician"} to {r.to ?? "a doctor still to be chosen"}, {day(r.created_at)}</p>{r.clinical_summary && <p className="mt-2 whitespace-pre-line rounded-lg bg-glass p-3">{r.clinical_summary}</p>}
      {me.role === "PATIENT" && r.to_provider_id && open && !r.consent && <div className="mt-3 rounded-lg bg-warn-soft p-3"><p className="mb-2">{r.to} cannot see your record yet.</p><Button small busy={allow.isPending} onClick={() => allow.mutate()}>Allow access for 90 days</Button></div>}
      {me.role !== "PATIENT" && r.to_provider_id && !r.consent && open && <p className="mt-2 text-sm text-warn">The patient has not allowed the specialist to see the record yet.</p>}
      {!!r.events?.length && <ol className="mt-3 border-l-2 border-haem/30 pl-4 text-sm">{r.events.map((e, i) => <li key={i} className="py-1"><b>{words(e.status)}</b>, {moment(e.at)}{e.note && `. ${e.note}`}</li>)}</ol>}
      {can("referral.manage") && open && <div className="mt-4 space-y-3"><Field label="Note (optional)"><Input value={note} onChange={(e) => setNote(e.target.value)} /></Field><div className="flex flex-wrap gap-2">
        {receiving && r.status === "PENDING" && <Button small busy={update.isPending} onClick={() => update.mutate("ACCEPTED")}>Accept referral</Button>}{receiving && r.status === "ACCEPTED" && <><Button small busy={update.isPending} onClick={() => update.mutate("COMPLETED")}>Mark completed</Button><Link href={`/app/patients/${r.patient_id}`} className="self-center font-semibold text-haem underline">Open record</Link></>}<Button small variant="danger" busy={update.isPending} onClick={() => update.mutate("REJECTED")}>{receiving ? "Decline" : "Withdraw"}</Button></div></div>}
    </li>
  );
}
export function Referrals({ patientId }: { patientId?: number }) {
  const can = useCan(), [open, setOpen] = useState(false), query = useGet<Referral[]>(`/referrals${patientId ? `?patient_id=${patientId}` : ""}`);
  return (
    <div className="space-y-4">{patientId && can("referral.create") && <Button onClick={() => setOpen(true)}><Plus className="size-4" />Refer to a specialist</Button>}
      <Load query={query}>{(l) => l.length ? <ul className="space-y-4">{l.map((r) => <ReferralCard key={r.referral_id} r={r} />)}</ul> : <Empty>No referrals yet.</Empty>}</Load>{open && patientId && <ReferralForm patientId={patientId} onClose={() => setOpen(false)} />}</div>
  );
}

// ---- follow-ups ----
export function FollowupForm({ patientId, onClose }: { patientId: number; onClose: () => void }) {
  const save = useAction((f: FormData) => api(`/patients/${patientId}/followups`, "POST", { date: f.get("date"), remarks: f.get("remarks") || null }), "Follow-up scheduled");
  return <Modal open onClose={onClose} title="Schedule a follow-up"><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(new FormData(e.currentTarget), { onSuccess: onClose }); }}><Field label="Date"><Input type="date" name="date" required min={isoDay()} /></Field><Field label="Remarks (optional)"><Input name="remarks" /></Field><Button type="submit" busy={save.isPending}>Schedule follow-up</Button></form></Modal>;
}
export function Followups() {
  const [offset, setOffset] = useState(0), query = useGet<Paged<Followup>>(`/followups?limit=20&offset=${offset}`);
  const update = useAction(({ id, status }: { id: number; status: string }) => api(`/followups/${id}`, "PATCH", { status }), "Follow-up updated");
  return <Load query={query}>{(page) => page.items.length ? <Section><ul className="divide-y divide-line">{page.items.map((f) => (
    <li key={f.followup_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0"><div><Link href={`/app/patients/${f.patient_id}`} className="font-semibold text-haem hover:underline">{f.patient}</Link><p>{day(f.date)}{f.status === "PAST" && <span className="ml-2"><Badge tone="eosin">Date passed</Badge></span>}</p><p className="text-sm text-muted">{f.remarks}</p></div>
      <div className="flex gap-2"><Button small variant="quiet" onClick={() => update.mutate({ id: f.followup_id, status: "COMPLETED" })}>Mark done</Button><Button small variant="ghost" onClick={() => update.mutate({ id: f.followup_id, status: "CANCELLED" })}>Cancel follow-up</Button></div></li>))}</ul><Pager page={page} onChange={setOffset} /></Section> : <Empty>No open follow-ups.</Empty>}</Load>;
}

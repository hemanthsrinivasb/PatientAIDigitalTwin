"use client";
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Copilot } from "./copilot";
import { Drafts, FollowupForm, Notes, Prescriptions, Referrals, Symptoms } from "./care";
import { Records } from "./records";
import { Timeline } from "./timeline";
import { Gaps, twinMarkers, TwinView } from "./twin";
import { AppointmentRow, BriefView } from "./visits";
import { Avatar } from "@/components/avatar";
import { Human } from "@/components/human";
import { Badge, Button, buttonClass, CountUp, Empty, Field, Input, Load, Modal, Notice, PageHead, Pager, Section, Select, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { day, moment, plural, words } from "@/lib/format";
import { useAction, useCan, useGet, useMe } from "@/lib/session";
import type { Appointment, Draft, Extracted, Followup, Paged, PatientRow, Referral, Twin } from "@/lib/types";

// ---- patients ----
export function PatientList() {
  const [search, setSearch] = useState(""), [q, setQ] = useState(""), [sort, setSort] = useState("last_name"), [offset, setOffset] = useState(0), me = useMe();
  const query = useGet<Paged<PatientRow>>(`/patients?${new URLSearchParams({ limit: "20", offset: String(offset), sort, ...(q && { q }) })}`);
  return <Section>
    <form className="mb-4 grid items-end gap-3 sm:grid-cols-[1fr_auto_auto]" onSubmit={(e) => { e.preventDefault(); setQ(search.trim()); setOffset(0); }}><Field label="Find by name or record number"><Input type="search" value={search} onChange={(e) => { setSearch(e.target.value); if (!e.target.value) setQ(""); }} /></Field><Field label="Order"><Select value={sort} onChange={(e) => setSort(e.target.value)}><option value="last_name">Name</option><option value="mrn">Record number</option>{me.role === "DOCTOR" && <option value="next_visit">Next visit</option>}</Select></Field><Button type="submit" variant="quiet">Search</Button></form>
    <Load query={query}>{(p) => p.items.length ? <><ul className="divide-y divide-line">{p.items.map((r) => <li key={r.patient_id}><Link href={`/app/patients/${r.patient_id}`} className="press grid grid-cols-[auto_1fr] items-center gap-x-3 rounded-xl px-2 py-3 hover:bg-glass sm:grid-cols-[auto_1.4fr_1fr_1.2fr] sm:gap-x-4"><Avatar patient name={r.name} age={r.age} gender={r.gender} className="row-span-3 self-start sm:row-span-1 sm:self-center" /><span><b className="text-haem">{r.name}</b><br /><span className="text-sm text-muted">{r.mrn}</span></span><span>{[r.age !== null && `${r.age} years`, words(r.gender)].filter(Boolean).join(", ")}</span><span className="text-sm text-muted">{r.next_visit ? `Next visit ${moment(r.next_visit)}` : ""}{r.allergies && <span className="block">Allergies: {r.allergies}</span>}</span></Link></li>)}</ul><Pager page={p} onChange={setOffset} /></>
      : <Empty>{q ? "No patient matches. You see only patients who gave you access." : me.role === "CAREGIVER" ? <>Nobody has given you access yet. Ask the patient to add <b>{me.email}</b> under Consent.</> : me.role === "DOCTOR" ? "No patients yet. They appear here once you accept an appointment or a referral and they agree." : "No patients yet. A doctor asks to add you to the care team, and the patient agrees."}</Empty>}</Load></Section>;
}
type Tab = "twin" | "brief" | "timeline" | "records" | "notes" | "prescriptions" | "referrals" | "symptoms" | "copilot";
export function Workspace() {
  const id = Number(useParams<{ id: string }>().id), router = useRouter(), can = useCan(), me = useMe(), tab = (useSearchParams().get("tab") ?? "twin") as Tab;
  const [followup, setFollowup] = useState(false), [team, setTeam] = useState(false);
  // Only what the twin tab already loaded: opening another tab must not count as opening the twin.
  const person = useQuery<Twin>({ queryKey: [`/patients/${id}/twin`], enabled: false }).data?.profile;
  const ask = useAction((f: FormData) => api(`/patients/${id}/care-team`, "POST", { email: f.get("email") }), "The patient has been asked");
  const tabs: [Tab, string][] = [["twin", "Digital twin"], ...(can("consultation.manage") ? [["brief", "Briefing"]] as [Tab, string][] : []), ["timeline", "Timeline"], ["records", "Records"], ["notes", "Notes"], ["prescriptions", "Prescriptions"], ...(me.role !== "NURSE" ? [["referrals", "Referrals"]] as [Tab, string][] : []), ...(can("symptoms.analyze") ? [["symptoms", "Symptoms"]] as [Tab, string][] : []), ...(can("copilot.use") ? [["copilot", "Copilot"]] as [Tab, string][] : [])];
  return <>
    <PageHead title={person ? `${person.first_name} ${person.last_name}` : "Patient record"} lead={person ? `Record number ${person.mrn}` : undefined} icon={person && <Avatar size="lg" patient name={person.first_name} age={person.age} gender={person.gender} />}>{can("followup.manage") && <Button variant="quiet" onClick={() => setFollowup(true)}>Schedule a follow-up</Button>}{can("consultation.manage") && <Button variant="quiet" onClick={() => setTeam(true)}>Add to care team</Button>}</PageHead>
    <Tabs label="Parts of the record" value={tab} options={tabs} onChange={(t) => router.replace(`/app/patients/${id}?tab=${t}`, { scroll: false })} />
    {tab === "twin" && <TwinView patientId={id} />}{tab === "brief" && <Section><BriefView patientId={id} /></Section>}{tab === "timeline" && <Timeline patientId={id} />}{tab === "records" && <Records patientId={id} />}{tab === "notes" && <Notes patientId={id} />}{tab === "prescriptions" && <Prescriptions patientId={id} />}{tab === "referrals" && <Referrals patientId={id} />}{tab === "symptoms" && <Symptoms patientId={id} />}{tab === "copilot" && <Copilot patientId={id} />}
    {followup && <FollowupForm patientId={id} onClose={() => setFollowup(false)} />}
    <Modal open={team} onClose={() => setTeam(false)} title="Add a nurse or care coordinator" description="The patient has to agree before they see anything."><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); ask.mutate(new FormData(e.currentTarget), { onSuccess: () => setTeam(false) }); }}><Field label="Their work email"><Input type="email" name="email" required /></Field><Button type="submit" busy={ask.isPending}>Ask the patient</Button></form></Modal>
  </>;
}

// ---- review of extracted values ----
function ReviewItem({ item, patientId }: { item: Extracted; patientId: number }) {
  const [edit, setEdit] = useState(false), [name, setName] = useState(item.name), [values, setValues] = useState(item.values);
  const send = useAction((decision: string) => api(`/patients/${patientId}/extractions/${item.extraction_id}/review`, "POST", { category: item.category, index: item.index, decision, ...(decision === "EDITED" && { name, values }) }));
  return (
    <li className="unverified rounded-xl bg-surface p-4">
      <div className="grid gap-4 md:grid-cols-2">
        <div><p className="text-sm text-muted">{words(item.label)}</p>
          {edit ? <div className="mt-1 grid gap-3 sm:grid-cols-2"><Field label="Name" className="sm:col-span-2"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>{Object.entries(values).map(([k, v]) => <Field key={k} label={words(k)}><Input type={k === "date" ? "date" : "text"} value={v} onChange={(e) => setValues({ ...values, [k]: e.target.value })} /></Field>)}</div>
            : <><p className="text-lg font-semibold">{item.name}</p><dl className="flex flex-wrap gap-x-5">{Object.entries(item.values).map(([k, v]) => <div key={k}><dt className="inline text-sm text-muted">{words(k)} </dt><dd className="inline font-semibold">{k === "date" ? day(v) : v}</dd></div>)}</dl></>}</div>
        <div><blockquote className="whitespace-pre-line rounded-lg border-l-[3px] border-eosin bg-eosin-soft/60 px-3 py-2">{item.quote}</blockquote><p className="mt-1 text-sm text-muted">{item.document_name}</p>
          <details className="mt-1 text-sm"><summary className="font-semibold">{words(item.confidence.level)} confidence</summary><ul className="list-disc pl-5 text-muted">{item.confidence.reasons.map((r) => <li key={r}>{r}</li>)}</ul></details></div>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">{edit ? <><Button small busy={send.isPending} onClick={() => send.mutate("EDITED")}>Save and approve</Button><Button small variant="ghost" onClick={() => setEdit(false)}>Keep original</Button></> : <><Button small busy={send.isPending} onClick={() => send.mutate("APPROVED")}>Approve</Button><Button small variant="quiet" onClick={() => setEdit(true)}>Correct</Button><Button small variant="danger" disabled={send.isPending} onClick={() => send.mutate("REJECTED")}>Reject</Button></>}</div>
    </li>
  );
}
interface Queue { patient_id: number; patient: string; mrn: string; items: Extracted[] }
export function ReviewQueue() {
  const query = useGet<Queue[]>("/clinical-intelligence/queue");
  return <><PageHead title="Review values" lead="These were read from documents automatically. Compare each with its source line. Only what you approve becomes part of the clinical record." />
    <Load query={query}>{(l) => l.length ? <div className="space-y-8">{l.map((p) => <section key={p.patient_id}><h2 className="mb-3 text-xl"><Link href={`/app/patients/${p.patient_id}`} className="hover:underline">{p.patient}</Link> <span className="font-sans text-base font-normal text-muted">{p.mrn}, {plural(p.items.length, "value")}</span></h2><ul className="space-y-3">{p.items.map((i) => <ReviewItem key={`${i.extraction_id}${i.category}${i.index}`} item={i} patientId={p.patient_id} />)}</ul></section>)}</div> : <Empty>Everything is reviewed. New values appear when a patient uploads a document.</Empty>}</Load></>;
}

// ---- home screens ----
function hello(name: string) { const h = new Date().getHours(); return `Good ${h < 12 ? "morning" : h < 18 ? "afternoon" : "evening"}, ${name}`; }
export function PatientHome() {
  const me = useMe(), id = me.patient_id!, twin = useGet<Twin>(`/patients/${id}/twin`), visits = useGet<Paged<Appointment>>("/appointments?upcoming=true&status=PENDING,APPROVED&limit=3");
  const [selected, setSelected] = useState<string | null>(null);
  return <>
    <PageHead big title={hello(me.first_name)}><Link href="/app/records" className={buttonClass("quiet")}>Add a document</Link><Link href="/app/copilot" className={buttonClass()}>Ask about my record</Link></PageHead>
    <Load query={twin} rows={5}>{(t) => { const markers = twinMarkers(t), picked = markers.find((m) => m.id === selected) ?? markers.find((m) => m.tone === "alert") ?? markers[0], active = t.medications.filter((m) => m.status === "ACTIVE"); return (
      <div className="grid gap-x-8 gap-y-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <section aria-label="Your digital twin" data-theme="dark" className="stage relative isolate flex flex-col overflow-hidden rounded-panel lg:row-span-3">
          <div className="pointer-events-none z-10 flex items-start justify-between p-6 pb-0 sm:p-8 sm:pb-0"><div className="min-h-24"><h2 className="text-lg font-semibold text-white/80">Your digital twin</h2>{picked && <p key={picked.id} className="drop-in mt-1"><b className="wide block text-[clamp(2.2rem,4vw,3.6rem)] leading-none [overflow-wrap:anywhere]">{picked.value}</b><span className="mt-2 block text-white/80">{picked.label}{picked.verified === false && ", not verified"}</span></p>}</div><Link href="/app/twin" className="press pointer-events-auto rounded-full bg-white/10 px-5 py-2.5 font-semibold hover:bg-white hover:text-deep">Open</Link></div>
          <Human dark own age={t.profile.age} gender={t.profile.gender} markers={markers} selected={picked?.id} onSelect={setSelected} className="h-[30rem] w-full lg:h-auto lg:min-h-[36rem] lg:max-h-[46rem] lg:grow" />
          {!markers.length && <p className="p-5 pt-0 text-white/80">Add your first report and its results appear here.</p>}
        </section>
        <Section title="What needs attention"><Gaps gaps={t.care_gaps} limit={4} /></Section>
        <Section plain title="Next appointments" action={<Link href="/app/appointments" className="font-semibold text-haem hover:underline">All appointments</Link>}><Load query={visits} rows={1}>{(v) => v.items.length ? <ul className="divide-y divide-line">{v.items.map((a) => <AppointmentRow key={a.appointment_id} a={a} />)}</ul> : <Empty action={<Link href="/app/appointments" className={buttonClass("quiet", true)}>Book an appointment</Link>}>Nothing planned.</Empty>}</Load></Section>
        <div className="grid gap-8 sm:grid-cols-2">
          <Section plain title="Medicines now">{active.length ? <ul className="space-y-2">{active.map((m) => <li key={m.id}><b>{m.name}</b> {m.details.dosage}<br /><span className="text-sm text-muted">{m.details.frequency}{m.details.ends && `, until ${day(m.details.ends)}`}</span></li>)}</ul> : <Empty>None prescribed here at the moment.</Empty>}</Section>
          <Section plain title="Latest results">{t.labs.length ? <ul className="space-y-2">{t.labs.slice(0, 4).map((l) => <li key={l.name + l.unit} className="flex justify-between gap-2"><span>{l.name}</span><b className={l.latest.outside ? "text-eosin-text" : ""}>{l.latest.value} {l.unit}{l.latest.outside && <span className="sr-only">, {l.latest.outside}</span>}</b></li>)}</ul> : <Empty>No results yet.</Empty>}</Section>
        </div>
      </div>); }}</Load></>;
}
export function DoctorHome() {
  const me = useMe();
  const visits = useGet<Paged<Appointment>>("/appointments?limit=8&status=PENDING,CONSULTING,APPROVED&upcoming=true"), queue = useGet<Queue[]>(me.verified ? "/clinical-intelligence/queue" : null), drafts = useGet<Draft[]>(me.verified ? "/prescription-drafts" : null), referrals = useGet<Referral[]>("/referrals?status=PENDING"), due = useGet<Paged<Followup>>(me.verified ? "/followups?limit=5" : null);
  const values = queue.data?.reduce((n, p) => n + p.items.length, 0), incoming = referrals.data?.filter((r) => r.direction === "INCOMING").length;
  const todo: [number | undefined, string, string][] = [[values, "document values to review", "/app/review"], [drafts.data?.length, "prescription drafts to approve", "/app/prescriptions"], [incoming, "referrals to answer", "/app/referrals"]];
  return <><PageHead big title={hello(`Dr. ${me.last_name}`)} />
    <ul data-theme="dark" className="stage mb-8 grid overflow-hidden rounded-panel p-2 sm:grid-cols-3">{todo.map(([n, label, href]) => <li key={href}><Link href={href} className="press group flex h-full items-start justify-between gap-4 rounded-[1.2rem] p-5 hover:bg-white/10 max-sm:items-center sm:p-6"><span className="max-sm:flex max-sm:items-center max-sm:gap-4"><b className={clsx("wide block text-6xl leading-none max-sm:min-w-20 max-sm:shrink-0 max-sm:text-5xl lg:text-7xl", !n && "text-white/45")}><CountUp value={n} /></b><span className="mt-3 block max-w-[16ch] text-lg text-white/85 max-sm:mt-0">{label}</span></span><ArrowUpRight className="size-6 shrink-0 text-white/50 transition group-hover:-translate-y-1 group-hover:translate-x-1 group-hover:text-white" aria-hidden /></Link></li>)}</ul>
    <div className="grid gap-8 lg:grid-cols-[1.6fr_1fr]"><Section title="Coming visits" action={<Link href="/app/appointments" className="font-semibold text-haem hover:underline">All appointments</Link>}><Load query={visits}>{(v) => v.items.length ? <ul className="divide-y divide-line">{v.items.map((a) => <AppointmentRow key={a.appointment_id} a={a} />)}</ul> : <Empty>No visits are booked. Patients can book the hours you set under Appointments.</Empty>}</Load></Section>
      <Section plain title="Follow-ups due">{me.verified ? <Load query={due}>{(f) => f.items.length ? <ul className="divide-y divide-line">{f.items.map((x) => <li key={x.followup_id} className="py-2.5 first:pt-0"><Link className="font-semibold text-haem hover:underline" href={`/app/patients/${x.patient_id}`}>{x.patient}</Link> {x.status === "PAST" && <Badge tone="eosin">Date passed</Badge>}<br /><span className="text-sm text-muted">{day(x.date)}. {x.remarks}</span></li>)}</ul> : <Empty>None open.</Empty>}</Load> : <Empty>Available after verification.</Empty>}</Section></div></>;
}
export function StaffHome() { const me = useMe(); return <><PageHead big title={me.role === "CAREGIVER" ? "People I care for" : hello(me.first_name)} lead={me.role === "CAREGIVER" ? undefined : "Patients whose care team you belong to."} /><PatientList /></>; }
export function PrescriptionPage() {
  const me = useMe();
  if (me.role === "PATIENT") return <><PageHead title="Prescriptions" /><Prescriptions patientId={me.patient_id!} /></>;
  return <><PageHead title="Prescription drafts" lead="A prescription is issued only when a doctor approves it." />{me.verified ? <Drafts /> : <Notice>Available after verification.</Notice>}</>;
}

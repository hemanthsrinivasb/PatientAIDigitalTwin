"use client";
import { Download, Pause, Play, Plus } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import { Change, ItemList, Outside, TrendChart, Verified } from "./bits";
import { ChangeList, nothingNew, standing } from "./changes";
import { type Marker, type Site } from "@/components/figure";
import { Avatar } from "@/components/avatar";
import { Human } from "@/components/human";
import { Badge, Button, Empty, Field, Input, Load, Modal, Notice, Section, Select, Switch, Textarea, toneOf } from "@/components/ui";
import { api, download } from "@/lib/api";
import { day, isoDay, plural, words } from "@/lib/format";
import { useAction, useCan, useGet, useMe } from "@/lib/session";
import type { Changes, Conflict, Gap, Item, Series, Twin } from "@/lib/types";

// Where a finding is drawn. Anything that matches nothing is still listed below the figure.
const PLACES: [RegExp, Site][] = [
  [/migraine|headache|epilep|neuro|stroke|anxi|depress/i, "head"], [/thyroid|tsh|throat|sinus|tonsil/i, "throat"],
  [/asthma|pneumon|bronch|cough|copd|oxygen|spo2|respiratory/i, "lungs"], [/hypertens|blood pressure|heart|cardi|pulse|cholesterol|ldl|hdl|triglycer/i, "heart"],
  [/\balt\b|\bast\b|bilirubin|liver|hepat|sgpt|sgot/i, "liver"], [/creatinine|urea|egfr|kidney|renal/i, "kidney"],
  [/gastr|stomach|abdom|reflux|bowel/i, "abdomen"], [/hba1c|glucose|diabet|h(?:a)?emoglobin|platelet|wbc|rbc|sugar|an(?:a)?emia/i, "blood"],
  [/knee|joint|arthr|sprain|fracture|bone/i, "joints"], [/rash|eczema|skin|dermat|psoria/i, "skin"]];
const place = (name: string) => PLACES.find(([pattern]) => pattern.test(name))?.[1];

export function twinMarkers(twin: Twin): Marker[] {
  const chosen = new Map<Site, Marker>();
  const put = (site: Site | undefined, marker: Omit<Marker, "site" | "id">) => {
    if (site && (!chosen.has(site) || (marker.tone === "alert" && chosen.get(site)!.tone !== "alert"))) chosen.set(site, { ...marker, site, id: site });
  };
  for (const s of [...twin.labs, ...twin.vitals]) put(place(s.name), { label: `${s.name}${s.latest.outside ? `, ${s.latest.outside === "high" ? "above" : "below"} range` : ""}`, value: `${s.latest.value} ${s.unit}`, tone: s.latest.outside ? "alert" : "plain", verified: s.latest.verified });
  const bp = twin.blood_pressure[0];
  if (bp) put("heart", { label: "Blood pressure", value: `${bp.details.value} ${bp.details.unit ?? ""}`, verified: bp.verified });
  for (const d of twin.diagnoses) put(place(d.name), { label: "Diagnosis", value: d.name, verified: d.verified });
  return [...chosen.values()];
}

// ---- the twin over time ----
const dated = (items: { observed_on: string | null }[]) => items.flatMap((i) => i.observed_on ?? []);
/** The years in which something in the record happened, oldest first, always ending with this year. */
export function yearsOf(twin: Twin) {
  const dates = [...[...twin.labs, ...twin.vitals].flatMap((s) => s.points.flatMap((p) => p.date ?? [])), ...dated([...twin.blood_pressure, ...twin.diagnoses, ...twin.medications, ...twin.resolved]), ...twin.consultations.map((c) => c.date), ...twin.resolved.flatMap((r) => r.resolved_on ?? [])];
  const now = new Date().getFullYear();
  return [...new Set([...dates.map((d) => +d.slice(0, 4)).filter((y) => y > 1900 && y < now), now])].sort((a, b) => a - b);
}
/** The record as it stood at the end of a year: the latest results then, and what was open then. */
export function twinAt(twin: Twin, year: number): Twin {
  const end = `${year}-12-31`, by = (d?: string | null) => !!d && d.slice(0, 10) <= end;
  const series = (list: Series[]) => list.flatMap((s) => { const points = s.points.filter((p) => by(p.date)); return points.length ? [{ ...s, points, latest: points[points.length - 1], change: null }] : []; });
  return { ...twin, labs: series(twin.labs), vitals: series(twin.vitals), blood_pressure: twin.blood_pressure.filter((b) => by(b.observed_on)),
    diagnoses: [...twin.diagnoses.filter((d) => by(d.observed_on)), ...twin.resolved.filter((r) => r.category === "diagnosis" && by(r.observed_on) && r.resolved_on && !by(r.resolved_on))],
    medications: twin.medications.filter((m) => by(m.observed_on) && (!m.details.ends || m.details.ends >= `${year}-01-01`)) };
}
const list = (names: string[]) => { const all = [...new Set(names)]; return all.length > 3 ? `${all.slice(0, 3).join(", ")} and ${all.length - 3} more` : all.join(", "); };
function newsOf(twin: Twin, year: number) {
  const then = (d?: string | null) => !!d && +d.slice(0, 4) === year, visits = twin.consultations.filter((c) => then(c.date)).length;
  const found = [...twin.diagnoses, ...twin.resolved.filter((r) => r.category === "diagnosis")].filter((d) => then(d.observed_on)).map((d) => d.name), over = twin.resolved.filter((r) => then(r.resolved_on)).map((r) => r.name);
  const results = [...twin.labs, ...twin.vitals].filter((s) => s.points.some((p) => then(p.date))).map((s) => s.name), started = twin.medications.filter((m) => then(m.observed_on)).map((m) => m.name);
  return [found.length && `Recorded: ${list(found)}.`, over.length && `Resolved: ${list(over)}.`, started.length && `Started: ${list(started)}.`, results.length && `Results: ${list(results)}.`, visits && `${plural(visits, "visit")}.`].filter(Boolean).join(" ") || "Nothing new was recorded this year.";
}
function Years({ twin, years, year, onChange }: { twin: Twin; years: number[]; year: number; onChange: (year: number) => void }) {
  const [playing, setPlaying] = useState(false), index = years.indexOf(year), now = year === years[years.length - 1];
  useEffect(() => {
    if (!playing) return;
    const next = setTimeout(() => { if (now) setPlaying(false); else onChange(years[index + 1]); }, now ? 0 : 2200);
    return () => clearTimeout(next);
  }, [playing, index, now, years, onChange]);
  const undated = [...twin.labs, ...twin.vitals].filter((s) => s.points.some((p) => !p.date)).length + [...twin.diagnoses, ...twin.medications].filter((i) => !i.observed_on).length;
  if (years.length < 2) return null;
  return (
    <div className="mt-4 border-t border-white/15 pt-5"><div className="flex items-start gap-3">
      <button aria-label={playing ? "Pause" : "Play the years"} onClick={() => { if (!playing && now) onChange(years[0]); setPlaying(!playing); }} className="press grid size-13 shrink-0 place-items-center rounded-full bg-white text-deep hover:bg-fluor">{playing ? <Pause className="size-5" /> : <Play className="size-5 translate-x-px" />}</button>
      <div className="min-w-0 grow"><label htmlFor="twin-year" className="flex flex-wrap items-baseline gap-x-3"><AnimatePresence mode="popLayout" initial={false}><motion.span key={year} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -12 }} className="wide text-5xl leading-none tabular-nums">{now ? "Now" : year}</motion.span></AnimatePresence></label>
        <input id="twin-year" type="range" min={0} max={years.length - 1} value={index} aria-valuetext={now ? "Now" : String(year)} onChange={(e) => { setPlaying(false); onChange(years[+e.target.value]); }} className="years mt-1 w-full" />
        <div aria-hidden className="flex justify-between text-sm tabular-nums text-muted"><span>{years[0]}</span><span>Now</span></div>
        <p aria-live="polite" className="mt-1 min-h-12">{newsOf(twin, year)}{!now && <span className="block text-sm text-muted">The lists on this page show the record as it is now.</span>}</p></div></div>
      {undated > 0 && <p className="mt-1 text-sm text-muted">{plural(undated, "item")} without a date {undated === 1 ? "is" : "are"} shown under Now only.</p>}</div>
  );
}
/** Only what changed since the last visit, as points on the body. */
function changeMarkers(c: Changes): Marker[] {
  const chosen = new Map<Site, Marker>(), rank = (m?: Marker) => (m?.tone === "alert" ? 2 : m?.tone === "good" ? 1 : 0);
  const put = (site: Site | undefined, m: Omit<Marker, "id" | "site">) => { const next = { ...m, pulse: true }; if (site && (!chosen.has(site) || rank(next as Marker) > rank(chosen.get(site)))) chosen.set(site, { ...next, site, id: site }); };
  for (const r of c.results) if (r.status !== "SAME") put(/^\d+\/\d+/.test(r.text ?? "") ? "heart" : place(r.name), { label: `${r.name}, ${standing(r.status).toLowerCase()}`, value: r.text ?? `${r.latest!.value} ${r.unit}`, tone: r.status === "WORSE" ? "alert" : r.status === "BETTER" ? "good" : "plain", verified: r.latest?.verified });
  for (const p of c.problems) put(place(p.name), { label: p.status === "RESOLVED" ? "Resolved" : "Added problem", value: p.name, tone: p.status === "RESOLVED" ? "good" : "plain", verified: p.verified });
  return [...chosen.values()];
}

export function Gaps({ gaps, limit }: { gaps: Gap[]; limit?: number }) {
  if (!gaps.length) return <Empty>Nothing needs attention in the recorded data.</Empty>;
  return <ul className="divide-y divide-line">{gaps.slice(0, limit).map((g, i) => (
    <li key={i} className="flex items-start justify-between gap-3 py-3 first:pt-0 last:pb-0"><div><p className="font-semibold">{g.title}</p><p className="text-sm text-muted">{g.detail} {g.basis}.</p></div>{g.severity !== "LOW" && <Badge tone={g.severity === "HIGH" ? "eosin" : "warn"}>{g.severity === "HIGH" ? "Important" : "Soon"}</Badge>}</li>))}</ul>;
}

export function Labs({ twin }: { twin: Twin }) {
  const all = useMemo(() => [...twin.labs, ...twin.vitals], [twin]);
  const [name, setName] = useState<string | null>(null);
  const series = all.find((s) => s.name + s.unit === name) ?? all[0];
  if (!series) return <Empty>No results yet. Upload a laboratory report and its values appear here.</Empty>;
  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,17rem)_1fr]">
      <ul className="max-h-80 space-y-1 overflow-y-auto pr-1">
        {all.map((s) => (
          <li key={s.name + s.unit}><button onClick={() => setName(s.name + s.unit)} aria-pressed={s === series} className="flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left hover:bg-glass aria-pressed:bg-haem-soft">
            <span><span className="font-semibold">{s.name}</span><br /><Outside value={s.latest.outside} /></span><span className="text-right tabular-nums"><b>{s.latest.value}</b> {s.unit}<br /><Change series={s} /></span></button></li>))}
      </ul>
      <div className="min-w-0"><div className="mb-2 flex flex-wrap items-baseline justify-between gap-2"><h3 className="text-lg">{series.name}</h3><Verified on={series.latest.verified} /></div><TrendChart key={series.name + series.unit} series={series} /></div>
    </div>
  );
}

function ResolveConflict({ conflict, patientId, onClose }: { conflict: Conflict; patientId: number; onClose: () => void }) {
  const [text, setText] = useState("");
  const save = useAction(() => api(`/patients/${patientId}/conflicts/${conflict.key}/resolve`, "POST", { resolution: text }), "Conflict resolved");
  return (
    <Modal open onClose={onClose} title={conflict.title} description="Write what you decided and why. Both records stay as they are.">
      <ul className="mb-4 space-y-2">{conflict.options.map((o, i) => <li key={i} className="rounded-lg bg-glass px-3 py-2"><b>{o.text}</b><br /><span className="text-sm text-muted">{o.source}</span></li>)}</ul>
      <form onSubmit={(e) => { e.preventDefault(); save.mutate(undefined, { onSuccess: onClose }); }}><Field label="Decision"><Textarea required value={text} onChange={(e) => setText(e.target.value)} /></Field><Button type="submit" busy={save.isPending} className="mt-4">Resolve conflict</Button></form>
    </Modal>
  );
}

const DETAILS: Record<string, [string, string][]> = {
  medication: [["dosage", "Dose"], ["frequency", "How often"]], lab: [["value", "Value"], ["unit", "Unit"], ["reference_range", "Range, such as 4.0 - 5.6"]], vital: [["value", "Value"], ["unit", "Unit"]],
};
function FactForm({ patientId, fact, onClose }: { patientId: number; fact?: Item & { category: string }; onClose: () => void }) {
  const [category, setCategory] = useState(fact?.category ?? "diagnosis");
  const save = useAction((form: FormData) => {
    const details = Object.fromEntries((DETAILS[category] ?? []).map(([k]) => [k, String(form.get(k) ?? "")]).filter(([, v]) => v));
    const body = { name: form.get("name"), details, observed_on: form.get("observed_on") || null };
    return fact ? api(`/patients/${patientId}/facts/${fact.fact_id}/correct`, "POST", { ...body, reason: form.get("reason"), status: form.get("status") }) : api(`/patients/${patientId}/facts`, "POST", { ...body, category });
  }, fact ? "Correction saved" : "Added to the record");
  return (
    <Modal open onClose={onClose} title={fact ? `Correct ${fact.name}` : "Add to the record"} description={fact ? "The earlier value is kept in the history." : undefined}>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate(new FormData(e.currentTarget), { onSuccess: onClose }); }}>
        {!fact && <Field label="Type" className="sm:col-span-2"><Select value={category} onChange={(e) => setCategory(e.target.value)}>{["diagnosis", "allergy", "medication", "lab", "vital", "finding", "history"].map((c) => <option key={c} value={c}>{words(c)}</option>)}</Select></Field>}
        <Field label="Name" className="sm:col-span-2"><Input name="name" required defaultValue={fact?.name} /></Field>
        {(DETAILS[category] ?? []).map(([key, label]) => <Field key={key} label={label}><Input name={key} defaultValue={fact?.details[key] ?? ""} /></Field>)}
        <Field label="Date"><Input type="date" name="observed_on" max={isoDay()} defaultValue={fact?.observed_on ?? ""} /></Field>
        {fact && <><Field label="Status"><Select name="status"><option value="ACTIVE">Still current</option><option value="RESOLVED">Resolved</option><option value="ENTERED_IN_ERROR">Entered by mistake</option></Select></Field><Field label="Reason for the change" className="sm:col-span-2"><Input name="reason" required /></Field></>}
        <div className="sm:col-span-2"><Button type="submit" busy={save.isPending}>{fact ? "Save correction" : "Add to record"}</Button></div>
      </form>
    </Modal>
  );
}

/** On a phone the figure is above the list, so it is brought back into view. */
function showBody() {
  const body = document.getElementById("body-view"), at = body?.getBoundingClientRect();
  if (at && (at.bottom < 200 || at.top > innerHeight - 200)) body!.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

export function TwinView({ patientId }: { patientId: number }) {
  const query = useGet<Twin>(`/patients/${patientId}/twin`), changes = useGet<Changes>(`/patients/${patientId}/changes`);
  const [year, setYear] = useState<number | null>(null), [fresh, setFresh] = useState(false), [look, setLook] = useState<"natural" | "survey">("natural");
  const years = useMemo(() => (query.data ? yearsOf(query.data) : []), [query.data]), now = years[years.length - 1], at = year ?? now;
  const can = useCan(), me = useMe();
  const [selected, setSelected] = useState<string | null>(null);
  const [conflict, setConflict] = useState<Conflict | null>(null);
  const [form, setForm] = useState<{ fact?: Item & { category: string } } | null>(null);
  const pdf = useAction(() => download(`/patients/${patientId}/summary.pdf`, "health-summary.pdf"));
  return (
    <Load query={query} rows={5}>{(twin) => {
      const past = at !== now, news = changes.data ? changeMarkers(changes.data) : [], born = twin.profile.date_of_birth, mine = me.patient_id === patientId;
      const markers = fresh ? news : twinMarkers(past ? twinAt(twin, at) : twin), shown = markers.find((m) => m.id === selected)?.id ?? markers.find((m) => m.tone === "alert")?.id ?? null, detail = markers.find((m) => m.id === shown);
      const fix = can("twin.correct") ? (category: string) => function Fix(item: Item) { return item.fact_id ? <Button small variant="ghost" onClick={() => setForm({ fact: { ...item, category } })}>Correct</Button> : null; } : () => undefined;
      return (
        <div className="space-y-8">
          <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
            <section id="body-view" aria-label="Body view" data-theme="dark" className="stage relative scroll-mt-20 overflow-hidden rounded-panel p-4 sm:p-6 lg:sticky lg:top-6">
              <div role="group" aria-label="Look of the figure" className="absolute right-4 top-4 z-20 flex rounded-full bg-white/10 p-1 backdrop-blur-md sm:right-6 sm:top-6">{([["natural", "Natural"], ["survey", "Scan"]] as const).map(([k, label]) => <button key={k} aria-pressed={look === k} onClick={() => setLook(k)} className="press min-h-9 rounded-full px-4 text-sm font-semibold text-white/80 aria-pressed:bg-white aria-pressed:text-deep pointer-coarse:min-h-11">{label}</button>)}</div>
              {/* The person is as old as they were in the chosen year. */}
              <Human age={past && born ? Math.max(0, at - +born.slice(0, 4)) : twin.profile.age} gender={twin.profile.gender} own={mine} dark scan={look} markers={markers} selected={shown} onSelect={setSelected} className="h-[32rem] w-full sm:h-[38rem]" />
              <div className="min-h-14 text-center">{detail ? <p><b className="font-display text-2xl">{detail.value}</b><br /><span className="text-muted">{detail.label}{detail.verified === false && ", not verified"}</span></p> : <p className="text-muted">{markers.length ? "Choose a point on the body." : past || fresh ? "Nothing to place on the body here." : "Results appear on the body as records are added."}</p>}</div>
              {!fresh && <Years twin={twin} years={years} year={at} onChange={setYear} />}
            </section>
            <div className="space-y-8">
              <Section plain className="!border-0 !pt-0">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-center gap-4"><Avatar size="lg" patient name={`${twin.profile.first_name} ${twin.profile.last_name}`} age={twin.profile.age} gender={twin.profile.gender} /><div><h2 className="text-3xl">{twin.profile.first_name} {twin.profile.last_name}</h2>
                    <p className="text-muted">{[twin.profile.age !== null && plural(twin.profile.age, "year"), words(twin.profile.gender), twin.profile.blood_group && `blood group ${twin.profile.blood_group}`].filter(Boolean).join(", ")}<br />Record number {twin.profile.mrn}</p></div></div>
                  <div className="flex gap-2">{can("twin.correct") && <Button small onClick={() => setForm({})}><Plus className="size-4" />Add</Button>}{me.patient_id === patientId && <Button small variant="quiet" busy={pdf.isPending} onClick={() => pdf.mutate()}><Download className="size-4" />PDF summary</Button>}</div>
                </div>
                {twin.unverified_count > 0 && <p className="mt-4 rounded-xl px-4 py-3 unverified">{plural(twin.unverified_count, "value")} read from documents {twin.unverified_count === 1 ? "is" : "are"} waiting for a clinician to check {twin.unverified_count === 1 ? "it" : "them"}.</p>}
              </Section>
              <Section title={mine ? "Since your last visit" : "Since the last visit"} action={news.length > 0 && <span className="flex items-center gap-2.5"><span className="text-sm">Show on the body</span><Switch label="Show changes on the body" checked={fresh} onCheckedChange={(on) => { if (on) showBody(); setFresh(on); setYear(null); setSelected(null); }} /></span>}>
                <Load query={changes} rows={1}>{(c) => <><ChangeList changes={c} />{!nothingNew(c) && c.results.some((r) => r.latest) && <p className="mt-3 text-sm text-muted">Better and worse compare with the range printed on the report.</p>}</>}</Load></Section>
              {twin.conflicts.length > 0 && <Section title="Records that disagree"><ul className="space-y-3">{twin.conflicts.map((c) => (
                <li key={c.key} className="rounded-lg bg-eosin-soft px-3.5 py-3"><p className="font-semibold">{c.title}</p><ul className="mt-1 list-disc pl-5 text-sm">{c.options.map((o, i) => <li key={i}>{o.text} ({o.source})</li>)}</ul>{can("twin.correct") && <Button small variant="quiet" className="mt-2" onClick={() => setConflict(c)}>Resolve</Button>}</li>))}</ul></Section>}
              <Section plain title="What needs attention"><Gaps gaps={twin.care_gaps} /></Section>
              <Section plain title="Allergies"><ItemList items={twin.allergies} none="No allergies recorded. This does not mean there are none." action={fix("allergy")} /></Section>
            </div>
          </div>
          <Section title="Results over time"><Labs twin={twin} /></Section>
          <div className="grid gap-x-8 gap-y-10 lg:grid-cols-2">
            <Section plain title="Medicines"><ItemList items={twin.medications.map((m) => ({ ...m, details: { ...m.details, state: m.status === "REPORTED" || !m.status ? "" : `(${words(m.status).toLowerCase()})` } }))} keys={["dosage", "frequency", "state"]} none="No medicines recorded." action={fix("medication")} /></Section>
            <Section plain title="Diagnoses"><ItemList items={twin.diagnoses} none="No diagnoses recorded." action={fix("diagnosis")} /></Section>
            <Section plain title="Visits">{twin.consultations.length ? <ul className="divide-y divide-line">{twin.consultations.map((c) => <li key={c.consultation_id} className="py-3 first:pt-0"><p className="font-semibold">{c.diagnosis ?? "No diagnosis recorded"}</p><p className="text-sm text-muted">{c.doctor}, {day(c.date)}</p>{c.symptoms && <p className="mt-1 text-sm">{c.symptoms}</p>}{c.notes && <p className="mt-1 whitespace-pre-line text-sm">{c.notes}</p>}</li>)}</ul> : <Empty>No visits recorded.</Empty>}</Section>
            <Section plain title="Follow-ups and care plans">{twin.followups.length + twin.care_plans.length ? <ul className="divide-y divide-line">{twin.followups.map((f) => <li key={f.followup_id} className="flex justify-between gap-3 py-3 first:pt-0"><div><p className="font-semibold">{day(f.date)}</p><p className="text-sm text-muted">{f.remarks || "No remarks"}</p></div><Badge tone={toneOf(f.status)}>{f.status === "PAST" ? "Date passed" : words(f.status)}</Badge></li>)}{twin.care_plans.map((c) => <li key={`plan${c.care_plan_id}`} className="py-3"><p className="font-semibold">{c.title}</p><p className="text-sm text-muted">{c.goal}</p></li>)}</ul> : <Empty>Nothing planned.</Empty>}</Section>
            {(twin.profile.medical_history || twin.history.length + twin.findings.length > 0) && <Section plain title="Medical history"><p className="mb-3 whitespace-pre-line">{twin.profile.medical_history}</p><ItemList items={[...twin.history, ...twin.findings]} none="" /></Section>}
          </div>
          <AnimatePresence>{conflict && <motion.div key="c"><ResolveConflict conflict={conflict} patientId={patientId} onClose={() => setConflict(null)} /></motion.div>}{form && <motion.div key="f"><FactForm patientId={patientId} fact={form.fact} onClose={() => setForm(null)} /></motion.div>}</AnimatePresence>
          <Notice tone="plain">This view organises recorded information. It is not a diagnosis.</Notice>
        </div>
      );
    }}</Load>
  );
}

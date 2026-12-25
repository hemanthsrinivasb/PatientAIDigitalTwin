"use client";
import { ArrowRight, FilePlus2 } from "lucide-react";
import { motion } from "motion/react";
import { Badge, type Tone } from "@/components/ui";
import { day } from "@/lib/format";
import type { Changes, Standing } from "@/lib/types";

const RESULT: Record<Standing, [string, Tone]> = { NEW: ["New", "plain"], BETTER: ["Better", "ok"], WORSE: ["Worse", "eosin"], CHANGED: ["Changed", "plain"], SAME: ["Unchanged", "plain"] };
export const standing = (s: Standing) => RESULT[s][0];
export const nothingNew = (c: Changes) => !(c.results.length + c.medicines.length + c.problems.length + c.documents.length);

function Row({ i, children, badge, tone }: { i: number; children: React.ReactNode; badge: string; tone: Tone }) {
  return <motion.li initial={{ opacity: 0, x: -14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(i, 8) * 0.05, type: "spring", damping: 26, stiffness: 300 }} className="flex items-start justify-between gap-3 py-2.5 first:pt-0 last:pb-0"><div>{children}</div><Badge tone={tone}>{badge}</Badge></motion.li>;
}
/** What reached the record since the last visit. "Better" and "worse" compare with the range printed on the report. */
export function ChangeList({ changes: c }: { changes: Changes }) {
  if (!c.since) return <p className="text-muted">No visit is recorded yet, so there is nothing to compare with.</p>;
  if (nothingNew(c)) return <p className="text-muted">Nothing new since the visit on {day(c.since)}.</p>;
  let i = 0;
  return (
    <div><p className="mb-3 text-muted">Since the visit with {c.doctor ?? "a doctor"} on {day(c.since)}.</p>
      <ul className="divide-y divide-line">
        {c.results.map((r) => <Row key={`r${r.name}${r.unit}`} i={i++} badge={RESULT[r.status][0]} tone={RESULT[r.status][1]}><p className="font-semibold">{r.name}</p>
          <p className="flex flex-wrap items-center gap-1.5 tabular-nums">{(r.previous || r.old_text) && <><span className="text-muted">{r.old_text ?? `${r.previous!.value} ${r.unit}`}</span><ArrowRight className="size-4 text-muted" aria-label="to" /></>}<b>{r.text ?? `${r.latest!.value} ${r.unit}`}</b>{r.latest && !r.latest.verified && <span className="text-sm text-muted">(not verified)</span>}</p></Row>)}
        {c.problems.map((p, k) => <Row key={`p${k}`} i={i++} badge={p.status === "RESOLVED" ? "Resolved" : "Added"} tone={p.status === "RESOLVED" ? "ok" : "plain"}><p className="font-semibold">{p.name}</p><p className="text-sm text-muted">Problem, {day(p.date)}{!p.verified && ", not verified"}</p></Row>)}
        {c.medicines.map((m, k) => <Row key={`m${k}`} i={i++} badge={m.status === "NEW" ? "New" : "Ended"} tone="plain"><p className="font-semibold">{m.name} {m.dosage}</p><p className="text-sm text-muted">Medicine, {day(m.date)}{m.verified === false && ", not verified"}</p></Row>)}
        {c.documents.map((d) => <Row key={`d${d.document_id}`} i={i++} badge="Added" tone="plain"><p className="flex items-center gap-2"><FilePlus2 className="size-4 shrink-0 text-haem" aria-hidden /><span className="[overflow-wrap:anywhere]">{d.name}</span></p></Row>)}
      </ul></div>
  );
}

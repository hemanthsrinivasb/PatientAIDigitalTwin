"use client";
import { useState } from "react";
import { Empty, Field, Load, Pager, Select } from "@/components/ui";
import { day, words } from "@/lib/format";
import { useGet } from "@/lib/session";
import type { Paged } from "@/lib/types";

type Event = { date: string | null; type: string; description: string };
export function Timeline({ patientId }: { patientId: number }) {
  const [type, setType] = useState(""), [offset, setOffset] = useState(0);
  const query = useGet<Paged<Event> & { types: string[] }>(`/patients/${patientId}/timeline?limit=40&offset=${offset}${type ? `&type=${type}` : ""}`);
  return (
    <Load query={query} rows={6}>{(page) => {
      const years = new Map<string, Event[]>();
      for (const e of page.items) { const y = e.date?.slice(0, 4) ?? "No date"; years.set(y, [...(years.get(y) ?? []), e]); }
      return <>
        <Field label="Show" className="mb-6 max-w-60"><Select value={type} onChange={(e) => { setType(e.target.value); setOffset(0); }}><option value="">Everything</option>{page.types.map((t) => <option key={t} value={t}>{words(t)}</option>)}</Select></Field>
        {!page.items.length && <Empty>No events yet. Appointments, visits and documents appear here as they happen.</Empty>}
        {[...years].map(([year, events]) => (
          <section key={year} className="reveal-on-scroll grid gap-x-6 sm:grid-cols-[11rem_1fr]">
            <h2 className="wide pb-4 text-5xl leading-none sm:sticky sm:top-20 sm:h-fit lg:text-6xl">{year}</h2>
            <ol className="relative mb-8 pl-6">
              <span aria-hidden className="grow-line absolute inset-y-0 left-0 w-0.5 rounded-full bg-linear-to-b from-haem via-haem/40 to-eosin/40" />
              {events.map((e, i) => <li key={i} className="reveal-on-scroll relative rounded-xl pb-5 last:pb-0"><span aria-hidden className={`absolute -left-[29px] top-1.5 size-3 rounded-full border-2 ring-4 ring-glass ${["CONSULTATION", "NOTE", "PRESCRIPTION"].includes(e.type) ? "border-haem bg-action" : "border-haem bg-surface"}`} />
                <p>{e.description}</p><p className="text-sm text-muted">{day(e.date)}, {words(e.type).toLowerCase()}</p></li>)}
            </ol>
          </section>
        ))}
        <Pager page={page} onChange={setOffset} />
      </>;
    }}</Load>
  );
}

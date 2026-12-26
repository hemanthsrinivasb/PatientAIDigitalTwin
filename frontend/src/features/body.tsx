"use client";
import { X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRef } from "react";
import type { Marker } from "@/components/figure";
import { Human, type HumanHandle } from "@/components/human";
import { Field, Select } from "@/components/ui";
import { type Place, placeKey, placeName, REGIONS, type Severity, type Side, spotOf } from "@/lib/avatar/body";

const LEVELS: [Severity, string][] = [["MILD", "Mild"], ["MODERATE", "Moderate"], ["SEVERE", "Severe"]];
const first = (text: string) => text[0].toUpperCase() + text.slice(1);
const OPTIONS: [string, Side | null][] = Object.entries(REGIONS).flatMap(([region, r]) => (r.paired ? [[region, "LEFT"], [region, "RIGHT"]] : [[region, null]]) as [string, Side | null][]);

export function placeMarkers(places: Place[]): Marker[] {
  return places.map((p) => ({ id: placeKey(p), site: REGIONS[p.region]?.site ?? "skin", spot: spotOf(p), label: first(placeName(p)), value: `${LEVELS.find(([k]) => k === p.severity)?.[1] ?? ""}`, tone: p.severity === "SEVERE" ? "alert" : "plain" }));
}

/** Tap the person, or choose from the list, to say where it hurts. */
export function BodyMarker({ age, gender, own, places, onChange }: { age?: number | null; gender?: string | null; own?: boolean; places: Place[]; onChange: (places: Place[]) => void }) {
  const human = useRef<HumanHandle>(null);
  const add = (region: string, side: Side | null, spot?: { bone: string; at: [number, number, number] } | null) => {
    const next: Place = { region, side, severity: "MODERATE", bone: spot?.bone ?? null, at: spot?.at ?? null }, key = placeKey(next), old = places.find((p) => placeKey(p) === key);
    if (!old && places.length >= 10) return;
    onChange(old ? places.map((p) => (p === old ? { ...next, severity: old.severity } : p)) : [...places, next]);
  };
  return (
    <div>
      <div data-theme="dark" className="stage overflow-hidden rounded-[1.2rem]"><Human ref={human} dark age={age} gender={gender} own={own} markers={placeMarkers(places)} onMark={(hit) => add(hit.region, hit.side, { bone: hit.bone, at: hit.at })} className="h-[30rem] w-full sm:h-[36rem]" /></div>
      <p className="mt-3 text-muted">Tap where it hurts. Drag, or use the arrows, to see the back.</p>
      <Field label="Or choose a place from the list" className="mt-3"><Select value="" onChange={(e) => { const [region, side] = e.target.value.split(":") as [string, Side | ""]; if (region) add(region, side || null, human.current?.anchor(region, side || null)); }}>
        <option value="">Choose</option>{OPTIONS.map(([region, side]) => <option key={placeKey({ region, side })} value={placeKey({ region, side })}>{first(placeName({ region, side }))}</option>)}</Select></Field>
      <ul className="mt-3 space-y-2" aria-label="Marked places"><AnimatePresence initial={false}>{places.map((p) => (
        <motion.li layout key={placeKey(p)} initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.9 }} transition={{ type: "spring", damping: 26, stiffness: 360 }} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-glass py-1.5 pl-4 pr-1.5">
          <b>{first(placeName(p))}</b>
          <div className="flex items-center gap-1"><div role="group" aria-label={`How bad is it, ${placeName(p)}`} className="flex rounded-lg bg-surface p-1">{LEVELS.map(([k, label]) => <button type="button" key={k} aria-pressed={p.severity === k} onClick={() => onChange(places.map((x) => (x === p ? { ...x, severity: k } : x)))} className={`press min-h-9 rounded-md px-2.5 text-sm font-semibold text-muted pointer-coarse:min-h-11 ${k === "SEVERE" ? "aria-pressed:bg-alert" : "aria-pressed:bg-action"} aria-pressed:text-white`}>{label}</button>)}</div>
            <button type="button" aria-label={`Remove ${placeName(p)}`} onClick={() => onChange(places.filter((x) => x !== p))} className="press grid size-9 place-items-center rounded-full text-muted hover:bg-haem-soft hover:text-ink pointer-coarse:size-11"><X className="size-4" /></button></div>
        </motion.li>))}</AnimatePresence></ul>
    </div>
  );
}

"use client";
import clsx from "clsx";
import { useEffect, useRef, useState } from "react";
import { UserRound } from "lucide-react";
import { TONES, type Tone } from "@/lib/avatar/person";
import { CAST, SCENES } from "@/lib/avatar/scenes";
import type { Role } from "@/lib/avatar/scenes/parts";
import type { SceneStage } from "@/lib/avatar/scenes/scene-stage";
import { useStill } from "@/lib/motion";

const SWATCH: Record<Tone, string> = { light: "#e8bfa3", medium: "#b57f61", deep: "#6d4333" };
const KEY = "scene-character";
function remembered(role: Role) {
  let id = CAST[role][0].id, tone: Tone = "medium";
  try { const s = JSON.parse(localStorage.getItem(KEY) ?? "{}"); if (CAST[role].some((c) => c.id === s.id)) id = s.id; if (TONES.includes(s.tone)) tone = s.tone; } catch { /* only a preference */ }
  return { id, tone };
}

/** The animated person on a staff home page. Decoration: everything it shows is also written on the page. */
export function RoleScene({ role, count = 0, className }: { role: Role; count?: number; className?: string }) {
  const box = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), stage = useRef<SceneStage | null>(null);
  const still = useStill(), [who, setWho] = useState<{ id: string; tone: Tone } | null>(null), [state, setState] = useState<"loading" | "ready" | "failed">("loading"), [open, setOpen] = useState(false);
  const number = useRef(count), first = useRef<Tone>("medium"), id = who?.id;
  useEffect(() => { const w = remembered(role); first.current = w.tone; setWho(w); }, [role]);
  useEffect(() => { number.current = count; stage.current?.setCount(count); }, [count]);

  useEffect(() => {
    if (!id) return;
    let off = false, clean = () => {};
    setState("loading");
    Promise.all([import("@/lib/avatar/scenes/scene-stage"), SCENES[role]()]).then(async ([{ SceneStage }, scene]) => {
      if (off) return;
      const theatre = new SceneStage(canvas.current!, still), holder = box.current!;
      stage.current = theatre; theatre.count = number.current;
      clean = () => { theatre.dispose(); stage.current = null; };
      await theatre.load(scene, CAST[role].find((c) => c.id === id)!, first.current);
      if (off) return;
      setState("ready");
      const sizes = new ResizeObserver(() => theatre.resize()); sizes.observe(holder);
      const seen = new IntersectionObserver(([e]) => (e.isIntersecting ? theatre.start() : theatre.stop())); seen.observe(holder);
      const move = (e: PointerEvent) => { const a = holder.getBoundingClientRect(); theatre.pointer((e.clientX - a.left - a.width / 2) / (innerWidth / 2), (e.clientY - a.top - a.height * 0.3) / (innerHeight / 2)); };
      const scroll = () => { const a = holder.getBoundingClientRect(); theatre.setZoom(-Math.min(0, a.top - 80) / (a.height * 0.8)); };
      if (!still) { addEventListener("pointermove", move, { passive: true }); addEventListener("scroll", scroll, { passive: true }); }
      clean = () => { sizes.disconnect(); seen.disconnect(); removeEventListener("pointermove", move); removeEventListener("scroll", scroll); theatre.dispose(); stage.current = null; };
    }).catch(() => { if (!off) setState("failed"); });
    return () => { off = true; clean(); };
  }, [role, id, still]);

  function choose(next: { id: string; tone: Tone }) {
    first.current = next.tone;
    if (next.id === who?.id) stage.current?.setTone(next.tone);
    setWho(next); try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* only a preference */ }
  }
  // Without 3D the page simply has no picture; nothing else depends on it.
  if (state === "failed") return <div data-scene={role} data-state="failed" className={className} />;
  return (
    <div ref={box} data-scene={role} data-state={state} className={clsx("relative select-none", className)}>
      <canvas key={`${id}-${still}`} ref={canvas} aria-hidden onClick={() => stage.current?.poke()} className={clsx("absolute inset-0 size-full transition-opacity duration-1000", !still && "cursor-pointer", state === "ready" ? "opacity-100" : "opacity-0")} />
      <div className="absolute bottom-3 right-3 flex items-center gap-1 rounded-full bg-deep/60 p-1 text-white ring-1 ring-white/15 backdrop-blur">
        {open && who && <>
          <div role="group" aria-label="Character" className="flex">{CAST[role].map((c) => <button key={c.id} aria-pressed={who.id === c.id} onClick={() => choose({ ...who, id: c.id })} className="press min-h-10 rounded-full px-3 text-sm font-semibold text-white/75 hover:text-white aria-pressed:bg-white aria-pressed:text-deep">{c.label}</button>)}</div>
          <div role="group" aria-label="Skin tone" className="flex">{TONES.map((t) => <button key={t} aria-label={`${t[0].toUpperCase()}${t.slice(1)} skin tone`} aria-pressed={who.tone === t} onClick={() => choose({ ...who, tone: t })} className="group grid size-10 place-items-center rounded-full"><span className="size-5 rounded-full ring-offset-2 ring-offset-deep group-aria-pressed:ring-2 group-aria-pressed:ring-white" style={{ background: SWATCH[t] }} /></button>)}</div></>}
        <button aria-label="Change the character" aria-expanded={open} onClick={() => setOpen(!open)} className="press grid size-10 place-items-center rounded-full hover:bg-white/15"><UserRound className="size-4" aria-hidden /></button>
      </div>
    </div>
  );
}

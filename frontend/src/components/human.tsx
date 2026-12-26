"use client";
import clsx from "clsx";
import { Hand, RotateCcw, RotateCw, ZoomOut } from "lucide-react";
import { useReducedMotion } from "motion/react";
import { useEffect, useImperativeHandle, useRef, useState } from "react";
import { Figure, Pin, type Marker, type Site } from "./figure";
import { personKey, type Tone, TONES } from "@/lib/avatar/person";
import type { Side, Spot } from "@/lib/avatar/body";
import type { AvatarStage, Hit } from "@/lib/avatar/stage";

export interface HumanHandle { anchor: (region: string, side: Side | null) => Spot | null }

const SWATCH: Record<Tone, string> = { light: "#e8bfa3", medium: "#b57f61", deep: "#6d4333" };
const levelOf = (scan: "natural" | "survey" | "follow" | number) => (typeof scan === "number" ? scan : scan === "natural" ? 1 : scan === "survey" ? 0 : 0.56);
const read = () => { try { const t = localStorage.getItem("avatar-tone") as Tone; return TONES.includes(t) ? t : "medium"; } catch { return "medium"; } };

/** The patient as an animated person of their age and gender, with findings pinned to the body. */
export function Human({ age, gender, markers = [], selected, onSelect, onMark, onReady, own, dark, scan = "natural", focus, bare, className, ref }: {
  age?: number | null; gender?: string | null; markers?: Marker[]; selected?: string | null; onSelect?: (id: string) => void; own?: boolean; dark?: boolean; className?: string;
  /** Given: a tap marks a place on the body instead of waving. */
  onMark?: (hit: Hit) => void; onReady?: () => void; ref?: React.Ref<HumanHandle>;
  /** natural: skin and clothes. survey: contour lines. follow: the scan line follows the pointer up and down. A number holds it at that share of the height. */
  scan?: "natural" | "survey" | "follow" | number;
  /** Given: the page decides where the camera looks. Null shows the whole body. */
  focus?: Site | null; /** Without the turn and wave buttons. */ bare?: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null), box = useRef<HTMLDivElement>(null), stage = useRef<AvatarStage | null>(null);
  const pins = useRef(new Map<string, HTMLButtonElement>()), live = useRef(markers), drag = useRef<{ x: number; moved: number } | null>(null), told = useRef(onReady), look = useRef(scan), aim = useRef(focus);
  const still = !!useReducedMotion(), key = personKey(age, gender);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading"), [close, setClose] = useState(false), [tone, setTone] = useState<Tone | null>(null);
  const [ripple, setRipple] = useState<{ x: number; y: number; n: number } | null>(null);
  useImperativeHandle(ref, () => ({ anchor: (region, side) => stage.current?.anchor(region, side) ?? null }), []);
  useEffect(() => { told.current = onReady; });
  useEffect(() => { look.current = scan; stage.current?.setScan(levelOf(scan)); }, [scan]);
  useEffect(() => { aim.current = focus; if (state === "ready" && focus !== undefined) stage.current?.focus(focus); }, [focus, state]);
  // Also once the points exist: a person who stands still is drawn only when asked.
  useEffect(() => { live.current = markers; if (state === "ready") stage.current?.once(); }, [markers, state]);

  useEffect(() => {
    let off = false, clean = () => {};
    setState("loading"); setClose(false);
    // The 3D code is large, so it is fetched only where a person is shown.
    import("@/lib/avatar/stage").then(async ({ AvatarStage }) => {
      if (off) return;
      const person = new AvatarStage(canvas.current!, still), holder = box.current!;
      stage.current = person;
      clean = () => { person.dispose(); stage.current = null; };
      person.onFrame = (place) => {
        for (const marker of live.current) {
          const pin = pins.current.get(marker.id), at = place(marker.spot ?? marker.site);
          if (!pin) continue;
          pin.style.visibility = at ? "visible" : "hidden";
          if (!at) continue;
          pin.style.transform = `translate(${at.x}px, ${at.y}px) translate(-50%, -50%)`;
          pin.dataset.behind = String(at.behind); pin.dataset.side = at.x > holder.clientWidth * 0.56 ? "left" : "right";
        }
      };
      const chosen = own ? read() : "medium";
      setTone(chosen);
      await person.load(key, chosen);
      if (off) return;
      person.setScan(levelOf(look.current), true);
      setState("ready"); told.current?.();
      const sizes = new ResizeObserver(() => person.resize()); sizes.observe(holder);
      const seen = new IntersectionObserver(([e]) => (e.isIntersecting ? person.start() : person.stop())); seen.observe(holder);
      const move = (e: PointerEvent) => {
        const area = holder.getBoundingClientRect();
        person.pointer((e.clientX - area.left - area.width / 2) / (innerWidth / 2), (e.clientY - area.top - area.height * 0.2) / (innerHeight / 2));
        if (look.current === "follow" && e.pointerType === "mouse" && !aim.current) person.setScan(Math.min(0.97, Math.max(0.04, 1 - (e.clientY - area.top - area.height * 0.07) / (area.height * 0.86))));
      };
      if (!still) addEventListener("pointermove", move, { passive: true });
      clean = () => { sizes.disconnect(); seen.disconnect(); removeEventListener("pointermove", move); person.dispose(); stage.current = null; };
    }).catch(() => { if (!off) setState("failed"); });
    return () => { off = true; clean(); };
  }, [key, still, own]);

  function pick(id: string) {
    const marker = markers.find((m) => m.id === id), site = marker?.spot ?? marker?.site ?? null, back = close && selected === id;
    stage.current?.focus(back ? null : site); setClose(!back); onSelect?.(id);
  }
  function tap(e: React.PointerEvent<HTMLCanvasElement>) {
    if (!onMark) return stage.current?.greet();
    const area = e.currentTarget.getBoundingClientRect(), x = e.clientX - area.left, y = e.clientY - area.top, hit = stage.current?.pick(x, y);
    if (!hit) return;
    setRipple({ x, y, n: e.timeStamp }); onMark(hit);
  }
  function paint(next: Tone) { setTone(next); stage.current?.setTone(next); try { localStorage.setItem("avatar-tone", next); } catch { /* only a preference */ } }
  // Without WebGL the line figure still shows every finding.
  if (state === "failed") return <div data-person={key} data-state="failed" className={clsx("relative", className)}><Figure dark={dark} markers={markers} selected={selected} onSelect={onSelect} className="size-full" /></div>;
  const control = "grid size-11 place-items-center rounded-full text-ink transition hover:bg-haem-soft active:scale-90";
  return (
    <div ref={box} data-person={key} data-state={state} className={clsx("relative touch-pan-y select-none", className)} onPointerEnter={() => stage.current?.setSmile(true)} onPointerLeave={() => stage.current?.setSmile(false)}>
      {state === "loading" && <Figure dark={dark} className="absolute inset-0 opacity-60" />}
      <canvas key={key} ref={canvas} aria-hidden className={clsx("absolute inset-0 size-full active:cursor-grabbing", onMark ? "cursor-crosshair" : "cursor-grab", " transition-opacity duration-500", state === "ready" ? "opacity-100" : "opacity-0")}
        onPointerDown={(e) => { drag.current = { x: e.clientX, moved: 0 }; stage.current?.hold(true); e.currentTarget.setPointerCapture(e.pointerId); }}
        onPointerMove={(e) => { const d = drag.current; if (!d) return; const by = e.clientX - d.x; d.x = e.clientX; d.moved += Math.abs(by); stage.current?.turn(by * 0.011); }}
        onPointerUp={(e) => { if (drag.current && drag.current.moved < 5) tap(e); drag.current = null; stage.current?.hold(false); }}
        onPointerCancel={() => { drag.current = null; stage.current?.hold(false); }} />
      {ripple && <span key={ripple.n} aria-hidden className="ripple pointer-events-none absolute size-16 rounded-full border-[3px] border-eosin" style={{ left: ripple.x - 32, top: ripple.y - 32 }} />}
      {state === "ready" && markers.map((m) => <Pin key={m.id} marker={m} on={selected === m.id} dark={dark} onClick={() => pick(m.id)} ref={(node) => { if (node) { pins.current.set(m.id, node); if (!node.style.transform) node.style.visibility = "hidden"; } else pins.current.delete(m.id); }} />)}
      {state === "ready" && !bare && <div className="absolute inset-x-0 bottom-2 flex items-center justify-center gap-2">
        <div className="flex rounded-full border border-line bg-surface/80 p-1 backdrop-blur">
          <button className={control} aria-label="Turn left" onClick={() => stage.current?.turn(-0.8)}><RotateCw className="size-4" /></button>
          {close ? <button className={control} aria-label="Show the whole body" onClick={() => { stage.current?.focus(null); setClose(false); }}><ZoomOut className="size-4" /></button>
            : !still && !onMark && <button className={control} aria-label="Wave" onClick={() => stage.current?.greet()}><Hand className="size-4" /></button>}
          <button className={control} aria-label="Turn right" onClick={() => stage.current?.turn(0.8)}><RotateCcw className="size-4" /></button>
        </div>
        {own && <div role="group" aria-label="Skin tone of your figure" className="flex rounded-full border border-line bg-surface/80 p-1 backdrop-blur">
          {TONES.map((t) => <button key={t} aria-label={`${t[0].toUpperCase()}${t.slice(1)} skin tone`} aria-pressed={tone === t} onClick={() => paint(t)} className="group grid size-11 place-items-center rounded-full"><span className="size-5 rounded-full ring-offset-2 ring-offset-surface transition group-hover:scale-110 group-aria-pressed:ring-2 group-aria-pressed:ring-haem" style={{ background: SWATCH[t] }} /></button>)}
        </div>}
      </div>}
    </div>
  );
}

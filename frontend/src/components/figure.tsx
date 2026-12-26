"use client";
import clsx from "clsx";
import { useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";
import type { Spot } from "@/lib/avatar/body";

export type Site = "head" | "throat" | "lungs" | "heart" | "liver" | "blood" | "kidney" | "abdomen" | "joints" | "skin";
/** "spot" is an exact point on the 3D person; the line figure uses the nearest named site. "pulse" draws attention to a change. */
export interface Marker { id: string; site: Site; spot?: Spot; label: string; value: string; tone?: "alert" | "plain" | "good"; verified?: boolean; pulse?: boolean }

// Position on the body: x across, y from the crown (0) to the feet (100), z towards the viewer.
const SITES: Record<Site, [number, number, number]> = {
  head: [2.5, 8, 5], throat: [0, 18, 3], lungs: [-6, 28, 6], heart: [3.5, 29, 7], liver: [-5, 38, 6],
  kidney: [6, 42, -5], abdomen: [1, 47, 7], blood: [18.6, 48, 1.5], joints: [6, 73, 3.6], skin: [-16.5, 38, 2],
};
type Ring = [y: number, cx: number, r: number, depth: number];
const HEAD: Ring[] = [[2, 0, 0.4, 0.5], [3.4, 0, 3.4, 4], [6, 0, 5.3, 6], [9, 0, 5.7, 6.4], [12.5, 0, 4.8, 5.6], [15.2, 0, 3.4, 4.4], [17, 0, 2.7, 3]];
const TORSO: Ring[] = [[16.6, 0, 2.7, 2.8], [19, 0, 3.4, 3.4], [20.6, 0, 7.2, 4.2], [22.4, 0, 11.4, 5.2], [25, 0, 12.4, 6.4], [30, 0, 11.6, 7.2], [37, 0, 9.8, 6.4], [43, 0, 9.1, 6], [49, 0, 10.6, 6.8], [53.5, 0, 10.9, 6.8]];
const ARM: Ring[] = [[21.6, 11, 1.2, 1.6], [23, 12.4, 2.6, 2.8], [26, 13.7, 3, 3.1], [32, 15, 2.6, 2.8], [40, 16.8, 2.2, 2.3], [46, 18.1, 2.2, 2.1], [54, 19.8, 1.4, 1.3], [57, 20.5, 1.9, 1], [61.5, 21.3, 0.5, 0.6]];
const LEG: Ring[] = [[52.5, 5.5, 5.2, 6], [58, 5.7, 5.3, 6], [66, 5.9, 4.3, 4.8], [74, 6, 3.1, 3.4], [80, 6.2, 3.4, 3.9], [88, 6.4, 2.2, 2.5], [94, 6.5, 1.6, 2], [97, 6.6, 2.1, 4.2], [98.6, 6.6, 1.8, 4]];

const mirror = (rings: Ring[]): Ring[] => rings.map(([y, x, r, d]) => [y, -x, r, d]);
function smooth(rings: Ring[], step = 0.9): Ring[] {
  const out: Ring[] = [];
  for (let i = 0; i < rings.length - 1; i++) {
    const [a, b] = [rings[i], rings[i + 1]];
    const n = Math.max(2, Math.round((b[0] - a[0]) / step));
    for (let k = 0; k < n; k++) {
      const t = k / n;
      // Cubic through four neighbours, so limbs curve instead of bending at each ring.
      const curve = (j: 1 | 2 | 3) => {
        const p = (rings[i - 1] ?? a)[j], q = a[j], r = b[j], s = (rings[i + 2] ?? b)[j];
        return Math.max(j === 1 ? -Infinity : 0.3, 0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t * t * t));
      };
      out.push([a[0] + (b[0] - a[0]) * t, curve(1), curve(2), curve(3)]);
    }
  }
  out.push(rings[rings.length - 1]);
  return out;
}
const PARTS = ([[HEAD, 20], [TORSO, 34], [ARM, 10], [mirror(ARM), 10], [LEG, 16], [mirror(LEG), 16]] as [Ring[], number][])
  .map(([rings, lines]) => ({ rings: smooth(rings), lines }));

/** A body drawn from its meridians. It turns with the pointer; markers stay on their place. */
export function Figure({ markers = [], selected, onSelect, dark, className, progress }: {
  markers?: Marker[]; selected?: string | null; onSelect?: (id: string) => void; dark?: boolean; className?: string; progress?: React.RefObject<number>;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const pins = useRef(new Map<string, HTMLButtonElement>());
  const still = useReducedMotion();
  const live = useRef({ markers, selected }), redraw = useRef(() => {});
  useEffect(() => { live.current = { markers, selected }; });

  useEffect(() => {
    const element = canvas.current!, holder = box.current!, context = element.getContext("2d")!;
    let width = 0, height = 0, frame = 0, visible = true, angle = -0.35, target = -0.35, pointer = false;
    const resize = () => {
      const ratio = Math.min(devicePixelRatio, 2);
      ({ width, height } = holder.getBoundingClientRect());
      element.width = width * ratio; element.height = height * ratio;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      if (still) draw();
    };
    const project = (x: number, y: number, z: number) => {
      const scale = height / 104, c = Math.cos(angle), s = Math.sin(angle);
      const px = x * c + z * s, pz = -x * s + z * c, near = 1 + pz / 160;
      return [width / 2 + px * scale * near, 2 * scale + y * scale, pz] as const;
    };
    function draw() {
      context.clearRect(0, 0, width, height);
      const shown = (progress?.current ?? 1) * 104;
      const stain = context.createLinearGradient(width * 0.3, 0, width * 0.7, height);
      if (dark) { stain.addColorStop(0, "#ff9cc0"); stain.addColorStop(0.42, "#e2619a"); stain.addColorStop(0.75, "#9a8ff0"); stain.addColorStop(1, "#7d78d8"); }
      else {
        // A canvas cannot read CSS variables, so take the current theme's values.
        const css = getComputedStyle(element), read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
        stain.addColorStop(0, read("--color-eosin", "#d6467c")); stain.addColorStop(0.45, "#8f45a0"); stain.addColorStop(1, read("--color-haem", "#4b45a8"));
      }
      context.strokeStyle = stain;
      const front = new Path2D(), side = new Path2D(), back = new Path2D();
      for (const { rings, lines } of PARTS) {
        for (let l = 0; l < lines; l++) {
          const turn = (l / lines) * Math.PI * 2, cos = Math.cos(turn), sin = Math.sin(turn);
          let last: readonly [number, number, number] | null = null;
          for (const [y, cx, r, d] of rings) {
            if (y > shown) break;
            const point = project(cx + r * cos, y, d * sin);
            if (last) {
              const facing = -cos * Math.sin(angle) + sin * Math.cos(angle);
              const path = facing > 0.35 ? front : facing > -0.15 ? side : back;
              path.moveTo(last[0], last[1]); path.lineTo(point[0], point[1]);
            }
            last = point;
          }
        }
      }
      for (const [path, alpha, line] of [[back, dark ? 0.16 : 0.13, 0.7], [side, dark ? 0.5 : 0.42, 0.9], [front, dark ? 0.95 : 0.8, 1.1]] as const) {
        context.globalAlpha = alpha; context.lineWidth = line; context.stroke(path);
      }
      context.globalAlpha = 1;
      for (const marker of live.current.markers) {
        const pin = pins.current.get(marker.id);
        if (!pin) continue;
        const [x, y, z] = project(...SITES[marker.site]);
        pin.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
        pin.style.visibility = SITES[marker.site][1] > shown ? "hidden" : "visible";
        pin.dataset.behind = String(z < -3);
        pin.dataset.side = x > width * 0.56 ? "left" : "right";
      }
    }
    const tick = (time: number) => {
      if (!pointer) target = Math.sin(time / 5200) * 0.55;
      angle += (target - angle) * 0.045;
      draw();
      frame = visible ? requestAnimationFrame(tick) : 0;
    };
    const move = (event: PointerEvent) => {
      const area = holder.getBoundingClientRect();
      pointer = event.clientX > area.left - 200 && event.clientX < area.right + 200 && event.clientY > area.top && event.clientY < area.bottom;
      if (pointer) target = ((event.clientX - area.left) / area.width - 0.5) * 1.5;
    };
    const sizes = new ResizeObserver(resize);
    sizes.observe(holder);
    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && !frame && !still) frame = requestAnimationFrame(tick);
    });
    seen.observe(holder);
    redraw.current = draw;
    resize();
    if (!still) window.addEventListener("pointermove", move, { passive: true });
    return () => { cancelAnimationFrame(frame); visible = false; sizes.disconnect(); seen.disconnect(); window.removeEventListener("pointermove", move); };
  }, [dark, still, progress]);

  // Without animation, a changed set of markers still needs one drawing.
  useEffect(() => { if (still) redraw.current(); }, [markers, still]);

  return (
    <div ref={box} className={clsx("relative", className)}>
      <canvas ref={canvas} className="absolute inset-0 size-full" aria-hidden />
      {markers.map((m) => <Pin key={m.id} marker={m} on={selected === m.id} dark={dark} onClick={() => onSelect?.(m.id)}
        ref={(node) => { if (node) pins.current.set(m.id, node); else pins.current.delete(m.id); }} />)}
    </div>
  );
}

/** A finding on the body. Its owner moves it; a dashed ring means nobody has verified the value. */
export function Pin({ marker: m, on, dark, onClick, ref }: { marker: Marker; on: boolean; dark?: boolean; onClick: () => void; ref: React.Ref<HTMLButtonElement> }) {
  const alert = m.tone === "alert", good = m.tone === "good", open = m.verified === false;
  return (
    <button ref={ref} onClick={onClick} aria-pressed={on} aria-label={`${m.label}: ${m.value}${open ? ", not verified" : ""}`}
      className="group absolute left-0 top-0 grid size-11 place-items-center will-change-transform hover:z-10 aria-pressed:z-10">
      {(alert || on || m.pulse) && <span aria-hidden className={clsx("pulse-ring absolute size-5 rounded-full", alert ? "bg-eosin" : good ? "bg-ok" : dark ? "bg-white" : "bg-haem")} />}
      <span className={clsx("pin-in relative block rounded-full transition-all duration-300", on ? "size-6" : "size-4 group-hover:size-5",
        open ? "border-2 border-dashed" : "border-2", alert ? "border-eosin" : good ? "border-ok" : dark ? "border-white" : "border-haem",
        open ? "bg-white/40" : alert ? "bg-eosin" : good ? "bg-ok" : dark ? "bg-white" : "bg-haem", "group-data-[behind=true]:opacity-40")} />
      <span className={clsx("pointer-events-none absolute w-max max-w-40 origin-left rounded-xl px-3 py-1.5 text-left text-sm leading-tight shadow-xl transition duration-200 group-data-[side=left]:right-10 group-data-[side=left]:origin-right group-data-[side=right]:left-10",
        dark ? "bg-white text-deep" : "bg-tip text-white", on ? "scale-100 opacity-100" : "scale-75 opacity-0 group-hover:scale-100 group-hover:opacity-100 group-focus-visible:scale-100 group-focus-visible:opacity-100")}>
        <b>{m.value}</b><br />{m.label}
      </span>
    </button>
  );
}

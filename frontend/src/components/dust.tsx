"use client";
import clsx from "clsx";
import { useEffect, useRef } from "react";
import { useStill } from "@/lib/motion";

/** Slow points of light with depth: near ones are larger and move more with the pointer. */
export function Dust({ amount = 46, className }: { amount?: number; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null), still = useStill();
  useEffect(() => {
    const el = canvas.current, g = el?.getContext("2d");
    if (still || !el || !g) return;
    const many = innerWidth < 700 ? amount / 2 : amount, dots = Array.from({ length: many }, () => ({ x: Math.random(), y: Math.random(), near: Math.random() ** 2, turn: Math.random() * 7, pink: Math.random() < 0.16 }));
    let frame = 0, last = 0, w = 0, h = 0, px = 0, py = 0, tx = 0, ty = 0, seen = true;
    const size = () => { const k = Math.min(devicePixelRatio, 1.5); w = el.clientWidth; h = el.clientHeight; el.width = w * k; el.height = h * k; g.setTransform(k, 0, 0, k, 0, 0); };
    const draw = (now: number) => {
      frame = requestAnimationFrame(draw);
      // About 30 pictures a second is enough for something this slow.
      if (now - last < 32) return;
      last = now; px += (tx - px) * 0.06; py += (ty - py) * 0.06;
      const t = now / 1000, ink = getComputedStyle(el).color; g.clearRect(0, 0, w, h);
      for (const d of dots) {
        const y = (((d.y - t * (0.004 + d.near * 0.012)) % 1) + 1) % 1, x = d.x * w + Math.sin(t * 0.25 + d.turn) * 18 - px * d.near * 46;
        g.globalAlpha = (0.18 + 0.5 * d.near) * (0.65 + 0.35 * Math.sin(t * 0.9 + d.turn)) * Math.min(1, y * 8, (1 - y) * 8);
        g.fillStyle = d.pink ? "#ff7fae" : ink; g.beginPath(); g.arc(x, y * h - py * d.near * 46, 0.8 + d.near * 2.4, 0, 7); g.fill();
      }
    };
    const go = () => { cancelAnimationFrame(frame); if (seen && !document.hidden) frame = requestAnimationFrame(draw); };
    const move = (e: PointerEvent) => { tx = e.clientX / innerWidth - 0.5; ty = e.clientY / innerHeight - 0.5; };
    const sizes = new ResizeObserver(size), eyes = new IntersectionObserver(([e]) => { seen = e.isIntersecting; go(); });
    size(); sizes.observe(el); eyes.observe(el); go(); addEventListener("pointermove", move, { passive: true }); document.addEventListener("visibilitychange", go);
    return () => { cancelAnimationFrame(frame); sizes.disconnect(); eyes.disconnect(); removeEventListener("pointermove", move); document.removeEventListener("visibilitychange", go); };
  }, [amount, still]);
  return still ? null : <canvas ref={canvas} aria-hidden className={clsx("pointer-events-none absolute inset-0 size-full", className)} />;
}

/** One listener for the whole page: light follows the pointer over panels, tiles tilt, main buttons lean towards it. */
export function PointerEffects() {
  const still = useStill();
  useEffect(() => {
    if (still || !matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    let held: HTMLElement[] = [], frame = 0;
    const clear = (el: HTMLElement) => ["--mx", "--my", "--rx", "--ry", "--dx", "--dy"].forEach((p) => el.style.removeProperty(p));
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const now: HTMLElement[] = [];
        for (const kind of ["glow", "tilt", "magnet"]) {
          const el = (e.target as Element | null)?.closest?.<HTMLElement>(`.${kind}`);
          if (!el) continue;
          const a = el.getBoundingClientRect(), x = e.clientX - a.left, y = e.clientY - a.top, fx = x / a.width - 0.5, fy = y / a.height - 0.5;
          now.push(el);
          if (kind === "glow") { el.style.setProperty("--mx", `${x}px`); el.style.setProperty("--my", `${y}px`); }
          if (kind === "tilt") { el.style.setProperty("--rx", `${-fy * 9}deg`); el.style.setProperty("--ry", `${fx * 9}deg`); }
          if (kind === "magnet") { el.style.setProperty("--dx", `${fx * 8}px`); el.style.setProperty("--dy", `${fy * 6}px`); }
        }
        held.filter((el) => !now.includes(el)).forEach(clear); held = now;
      });
    };
    addEventListener("pointermove", move, { passive: true });
    return () => { removeEventListener("pointermove", move); cancelAnimationFrame(frame); held.forEach(clear); };
  }, [still]);
  return null;
}

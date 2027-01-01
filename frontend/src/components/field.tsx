"use client";
import { motion } from "motion/react";
import { usePathname } from "next/navigation";
import { Dust, PointerEffects } from "./dust";

const LINES = 9;
/** A globe of meridians behind the workspace. It turns when the page changes; points of light drift in front of it. */
export function Field() {
  const path = usePathname();
  // The same page always shows the same side.
  const turn = [...path].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 997, 7) / 997;
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden text-haem">
      <svg viewBox="-500 -500 1000 1000" className="absolute -right-[22vmax] -top-[30vmax] size-[78vmax] rotate-[18deg] opacity-[0.1] dark:opacity-[0.2]" fill="none" stroke="currentColor" strokeWidth="1.1">
        {Array.from({ length: LINES }, (_, i) => { const rx = Math.abs(Math.cos(((i + turn) / LINES) * Math.PI)) * 480; return <motion.ellipse key={i} ry={480} initial={false} animate={{ rx }} transition={{ duration: 1.4, ease: [0.2, 0.7, 0.2, 1] }} />; })}
        {[-0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75].map((h) => <ellipse key={h} cy={h * 480} rx={Math.sqrt(1 - h * h) * 480} ry={Math.sqrt(1 - h * h) * 70} />)}
      </svg>
      <Dust className="opacity-70" /><PointerEffects />
    </div>
  );
}

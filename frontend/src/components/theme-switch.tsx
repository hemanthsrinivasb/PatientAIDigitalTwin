"use client";
import { Pause, Sparkles } from "lucide-react";
import { useMotion } from "@/lib/motion";
import clsx from "clsx";
import { Monitor, Moon, Sun } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { type ThemeChoice, useTheme } from "@/lib/theme";

const centre = (el: Element) => { const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
// The server cannot know the theme, so icons wait until the page is running.
function useReady() { const [ready, set] = useState(false); useEffect(() => set(true), []); return ready; }

/** One button in the top bar: light to dark and back. */
export function ThemeSwitch({ className }: { className?: string }) {
  const { theme, setChoice } = useTheme(), ready = useReady(), dark = ready && theme === "dark";
  return (
    <button type="button" aria-label={dark ? "Switch to light mode" : "Switch to dark mode"} data-testid="theme-switch" className={clsx("press relative grid size-11 place-items-center overflow-hidden rounded-full", className)}
      onClick={(e) => setChoice(dark ? "light" : "dark", centre(e.currentTarget))}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={dark ? "moon" : "sun"} initial={{ y: 18, rotate: -90, opacity: 0 }} animate={{ y: 0, rotate: 0, opacity: 1 }} exit={{ y: -18, rotate: 90, opacity: 0 }} transition={{ type: "spring", damping: 16, stiffness: 260 }}>
          {dark ? <Moon className="size-5" aria-hidden /> : <Sun className="size-5" aria-hidden />}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

const CHOICES: [ThemeChoice, string, typeof Sun][] = [["light", "Light", Sun], ["dark", "Dark", Moon], ["system", "Same as this device", Monitor]];
/** Light, dark or the device setting, for the Settings page. */
export function ThemeChoices() {
  const { choice, setChoice } = useTheme(), ready = useReady();
  return (
    <div role="radiogroup" aria-label="Colour theme" className="grid gap-2 sm:grid-cols-3">
      {CHOICES.map(([value, label, Icon]) => {
        const on = ready && choice === value;
        return (
          <button key={value} type="button" role="radio" aria-checked={on} onClick={(e) => setChoice(value, centre(e.currentTarget))}
            className={clsx("press flex min-h-14 items-center gap-3 rounded-xl border px-4 py-3 text-left font-semibold transition-colors", on ? "border-haem bg-haem-soft text-ink" : "border-line bg-surface text-muted hover:border-haem hover:text-ink")}>
            <Icon className="size-5 shrink-0" aria-hidden />{label}
          </button>
        );
      })}
    </div>
  );
}
export function MotionChoices() {
  const { choice, setChoice } = useMotion(), ready = useReady();
  return (
    <div role="radiogroup" aria-label="Motion" className="grid gap-2 sm:grid-cols-3">
      {([["full", "Full", Sparkles], ["calm", "Calm", Pause]] as const).map(([value, label, Icon]) => {
        const on = ready && choice === value;
        return <button key={value} type="button" role="radio" aria-checked={on} onClick={() => setChoice(value)}
          className={clsx("press flex min-h-14 items-center gap-3 rounded-xl border px-4 py-3 text-left font-semibold transition-colors", on ? "border-haem bg-haem-soft text-ink" : "border-line bg-surface text-muted hover:border-haem hover:text-ink")}><Icon className="size-5 shrink-0" aria-hidden />{label}</button>;
      })}
    </div>
  );
}

"use client";
import { useCallback, useSyncExternalStore } from "react";

export type ThemeChoice = "light" | "dark" | "system";
const KEY = "theme";
const listeners = new Set<() => void>();

/** Runs in <head> before the page paints, so a dark page never flashes light. Kept in step with apply() below. */
export const THEME_SCRIPT = `try{var c=localStorage.getItem("${KEY}"),d=c==="dark"||(c!=="light"&&matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.dataset.theme=d?"dark":"light"}catch(e){}`;

function stored(): ThemeChoice {
  try { const c = localStorage.getItem(KEY); return c === "light" || c === "dark" ? c : "system"; } catch { return "system"; }
}
const systemDark = () => matchMedia("(prefers-color-scheme: dark)").matches;
const resolve = (choice: ThemeChoice) => (choice === "system" ? (systemDark() ? "dark" : "light") : choice);
function apply(choice: ThemeChoice) {
  const theme = resolve(choice), root = document.documentElement;
  root.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0a0820" : "#f0eff7");
}

function subscribe(fn: () => void) {
  listeners.add(fn);
  const media = matchMedia("(prefers-color-scheme: dark)");
  const follow = () => { if (stored() === "system") apply("system"); listeners.forEach((l) => l()); };
  const other = (e: StorageEvent) => { if (e.key === KEY) { apply(stored()); listeners.forEach((l) => l()); } };
  media.addEventListener("change", follow); addEventListener("storage", other);
  return () => { listeners.delete(fn); media.removeEventListener("change", follow); removeEventListener("storage", other); };
}

/** The saved choice and the theme it gives. A change spreads out as a circle from `from`, where the browser can. */
export function useTheme() {
  const choice = useSyncExternalStore(subscribe, stored, () => "system" as ThemeChoice);
  const theme = useSyncExternalStore(subscribe, () => resolve(stored()), () => "light" as const);
  const setChoice = useCallback((next: ThemeChoice, from?: { x: number; y: number }) => {
    const save = () => { try { if (next === "system") localStorage.removeItem(KEY); else localStorage.setItem(KEY, next); } catch { /* only a preference */ } apply(next); listeners.forEach((l) => l()); };
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const doc = document as Document & { startViewTransition?: (fn: () => void) => { ready: Promise<void> } };
    if (resolve(next) === resolve(stored()) || still || !doc.startViewTransition) return save();
    const { x, y } = from ?? { x: innerWidth / 2, y: 0 };
    const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    doc.startViewTransition(save).ready.then(() => {
      document.documentElement.animate({ clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
        { duration: 520, easing: "cubic-bezier(0.4, 0, 0.2, 1)", pseudoElement: "::view-transition-new(root)" });
    }).catch(() => {});
  }, []);
  return { choice, theme, setChoice };
}

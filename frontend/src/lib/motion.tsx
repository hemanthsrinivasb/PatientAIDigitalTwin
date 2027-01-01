"use client";
import { useCallback, useSyncExternalStore } from "react";

export type MotionChoice = "full" | "calm";
const KEY = "motion";
const listeners = new Set<() => void>();
const QUERY = "(prefers-reduced-motion: reduce)";
const device = () => matchMedia(QUERY).matches;
const stored = (): MotionChoice => { try { return localStorage.getItem(KEY) === "calm" ? "calm" : "full"; } catch { return "full"; } };
const apply = () => { document.documentElement.dataset.motion = stored(); };

/** Runs in <head>, so calm pages never start moving first. */
export const MOTION_SCRIPT = `try{document.documentElement.dataset.motion=localStorage.getItem("${KEY}")==="calm"?"calm":"full"}catch(e){}`;

function subscribe(fn: () => void) {
  listeners.add(fn);
  const other = (e: StorageEvent) => { if (e.key === KEY) { apply(); listeners.forEach((l) => l()); } };
  addEventListener("storage", other);
  const media = matchMedia(QUERY); media.addEventListener("change", fn);
  return () => { listeners.delete(fn); removeEventListener("storage", other); media.removeEventListener("change", fn); };
}
/** The choice made in Settings, for this browser. */
export function useMotion() {
  const choice = useSyncExternalStore(subscribe, stored, () => "full" as MotionChoice);
  const setChoice = useCallback((next: MotionChoice) => {
    try { if (next === "calm") localStorage.setItem(KEY, next); else localStorage.removeItem(KEY); } catch { /* only a preference */ }
    apply(); listeners.forEach((l) => l());
  }, []);
  return { choice, setChoice };
}
/** The same question outside a component, asked at the moment of an action. */
export const isStill = () => stored() === "calm" || device();
/** True when things should keep still: the device asks for less motion, or "calm" is chosen. */
export function useStill() { return useSyncExternalStore(subscribe, isStill, () => false); }

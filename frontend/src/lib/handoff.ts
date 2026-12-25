import { useEffect, useRef } from "react";

/** Passes a value to the next screen in memory. Health details must not end up in an address or the browser history. */
const box = new Map<string, string>();
export function put(key: string, value: string) { box.set(key, value); dispatchEvent(new Event("handoff")); }
export function useHandoff(key: string, use: (value: string) => void) {
  const latest = useRef(use);
  useEffect(() => { latest.current = use; });
  useEffect(() => {
    const check = () => { const value = box.get(key); if (value === undefined) return; box.delete(key); latest.current(value); };
    check(); addEventListener("handoff", check);
    return () => removeEventListener("handoff", check);
  }, [key]);
}

"use client";
import { CircleAlert, X } from "lucide-react";
import { Tick } from "./ui";
import { AnimatePresence, motion } from "motion/react";
import { createContext, useCallback, useContext, useRef, useState } from "react";

type Show = (message: string, kind?: "ok" | "error") => void;
const Context = createContext<Show>(() => {});
export const useToast = () => useContext(Context);

export function Toaster({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<{ id: number; message: string; kind: "ok" | "error" }[]>([]);
  const next = useRef(0);
  const close = (id: number) => setItems((all) => all.filter((i) => i.id !== id));
  const show = useCallback<Show>((message, kind = "ok") => {
    const id = next.current++;
    setItems((all) => [...all.slice(-2), { id, message, kind }]);
    setTimeout(() => close(id), kind === "error" ? 9000 : 4500);
  }, []);
  return (
    <Context.Provider value={show}>
      {children}
      <div aria-live="polite" className="fixed inset-x-4 bottom-24 z-[60] flex flex-col items-end gap-2 sm:left-auto sm:right-6 sm:w-96 lg:bottom-6">
        <AnimatePresence>
          {items.map((item) => (
            <motion.div key={item.id} layout initial={{ opacity: 0, y: 16, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, x: 24 }} transition={{ type: "spring", damping: 22, stiffness: 320 }}
              className="flex w-full items-start gap-3 rounded-2xl bg-deep px-4 py-3 text-white shadow-xl">
              {item.kind === "ok" ? <Tick className="mt-0.5 size-5 shrink-0 text-[#8fe0bf]" /> : <CircleAlert className="mt-0.5 size-5 shrink-0 text-[#ff9dbf]" />}
              <p className="grow">{item.message}</p>
              <button onClick={() => close(item.id)} aria-label="Dismiss" className="-m-2 grid size-10 shrink-0 place-items-center"><X className="size-4" /></button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </Context.Provider>
  );
}

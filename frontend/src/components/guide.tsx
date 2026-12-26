"use client";
import clsx from "clsx";
import { ArrowRight, MessageCircleQuestion, Send, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { type Topic, understand } from "@/lib/guide";
import { put } from "@/lib/handoff";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";
import type { Me, Paged, PatientRow } from "@/lib/types";

interface Action { label: string; run: () => void }
interface Line { id: number; mine?: boolean; text: string; actions?: Action[]; urgent?: boolean }
const IDEAS: Record<string, string[]> = {
  PATIENT: ["Take me to my allergies", "How do I order medicines?", "Doctors near me", "Mark where it hurts"], DOCTOR: ["Open review values", "How do I set my hours?", "How do I write a prescription?"],
  ADMIN: ["How do I add a doctor?", "Open the audit log", "Is the system working?"], PHARMACIST: ["How do I accept an order?", "Dark mode"], OUT: ["What is Meridian?", "Create an account", "I am a doctor"],
};
const OTHER = ["Open my appointments", "Change my password", "Dark mode"];
const CARERS = ["DOCTOR", "NURSE", "CARE_COORDINATOR", "CAREGIVER"];

/** Waits until the page has loaded the section, then scrolls to it and marks it for a moment.
 *  What loads above it can push it away again, so it is followed until it stays put or the person scrolls. */
function reach(section: string) {
  const started = Date.now(), smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches, moves = ["wheel", "touchstart", "keydown", "pointerdown"];
  let marked: HTMLElement | null = null, settled = 0, last = NaN, stopped = false;
  const stop = () => { stopped = true; moves.forEach((m) => removeEventListener(m, stop, true)); };
  const look = () => {
    if (stopped) return;
    const place = document.getElementById(section);
    if (Date.now() - started > 10_000 || (settled && Date.now() - settled > 1500)) return stop();
    if (place) {
      if (place !== marked) {
        marked = place; settled = Date.now();
        place.classList.add("arrived"); setTimeout(() => place.classList.remove("arrived"), 2600);
        place.tabIndex = -1; place.focus({ preventScroll: true });
        place.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "start" });
      } else {
        const top = place.getBoundingClientRect().top, bottom = scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
        // Only when no scroll is running: the position is the same as at the last look.
        if (Math.abs(top - last) < 1 && (top < 0 || (top > 160 && !bottom))) { settled = Date.now(); place.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "start" }); }
        last = top;
      }
    }
    setTimeout(look, 120);
  };
  setTimeout(() => { if (!stopped) { moves.forEach((m) => addEventListener(m, stop, true)); look(); } }, 60);
}

function Chat({ me, onClose, lines, setLines }: { me: Me | null; onClose: () => void; lines: Line[]; setLines: React.Dispatch<React.SetStateAction<Line[]>> }) {
  const router = useRouter(), path = usePathname(), { setChoice } = useTheme(), [text, setText] = useState(""), [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null), field = useRef<HTMLInputElement>(null), count = useRef(lines.length);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [lines, busy]);
  useEffect(() => { field.current?.focus({ preventScroll: true }); }, []);
  const add = (line: Omit<Line, "id">) => setLines((all) => [...all, { ...line, id: ++count.current }]);
  // A phone has no room for the page and the chat together.
  const leave = () => { if (matchMedia("(width < 40rem)").matches) onClose(); };

  function open(topic: Topic): boolean {
    let to = topic.path || "";
    if (topic.tab) {
      const patient = /^\/app\/patients\/\d+/.exec(path)?.[0];
      if (!patient) return false;
      to = `${patient}?tab=${topic.tab}`;
    }
    if (to !== path) router.push(to);
    if (topic.section) reach(topic.section);
    leave();
    return true;
  }
  const link = (topic: Topic): Action => ({ label: `Open ${topic.title}`, run: () => { if (!open(topic)) choosePatient(topic); } });
  function choosePatient(topic: Topic) {
    router.push(me?.role === "CAREGIVER" ? "/app" : "/app/patients");
    add({ text: `${topic.title} belongs to one patient. Open the patient first, then ask me again. You can also type the patient's name.` });
  }
  async function byName(name: string) {
    const found = await api<Paged<PatientRow>>(`/patients?${new URLSearchParams({ q: name, limit: "4" })}`);
    const go = (p: PatientRow) => { router.push(`/app/patients/${p.patient_id}`); leave(); };
    if (found.items.length === 1) { go(found.items[0]); add({ text: `Opened ${found.items[0].name}.` }); return true; }
    if (found.items.length) { add({ text: "Which patient do you mean?", actions: found.items.map((p) => ({ label: `${p.name}, ${p.mrn}`, run: () => go(p) })) }); return true; }
    return false;
  }

  async function ask(question: string) {
    question = question.trim();
    if (!question || busy) return;
    setText(""); add({ mine: true, text: question }); setBusy(true);
    // A short pause, so the answer is seen to follow the question.
    await new Promise((r) => setTimeout(r, 260));
    try {
      const reply = understand(question, me);
      if (reply.kind === "emergency") add({ urgent: true, text: "This can need emergency care. Call your local emergency number or go to the nearest emergency department now." });
      else if (reply.kind === "help") add({ text: "I open pages and sections for you and explain how to use Meridian. Tell me where you want to go, or ask how something works.", actions: ideas.slice(0, 3).map((i) => ({ label: i, run: () => ask(i) })) });
      else if (reply.kind === "theme") { setChoice(reply.dark ? "dark" : "light", { x: innerWidth - 40, y: innerHeight - 40 }); add({ text: `Switched to ${reply.dark ? "dark" : "light"} mode.` }); }
      else if (reply.kind === "copilot") add({ text: "That is about your health record. The copilot can look it up and name the source.", actions: [{ label: "Ask the copilot", run: () => { put("copilot", question); router.push("/app/copilot"); leave(); } }] });
      else {
        // "Open Kavya Rao": a name is only looked up when it is not a page.
        const name = question.replace(/^(?:please\s+)?(?:open|show|find|go to|take me to|see)\s+/i, "").replace(/\b(?:the\s+)?patient\b/gi, "").replace(/['’]s\b.*$/, "").trim();
        const mayName = !!me?.verified && CARERS.includes(me.role) && /^[\p{L}\d][\p{L}\d .'-]{1,60}$/u.test(name) && name.split(/\s+/).length <= 3;
        if ((reply.kind === "none" || /\bpatient\b.+/i.test(question)) && mayName && await byName(name)) return;
        if (reply.kind === "none") add({ text: "I do not know that one. I can open any page and explain how it works. Try one of these.", actions: ideas.slice(0, 3).map((i) => ({ label: i, run: () => ask(i) })) });
        else if (reply.kind === "go") { if (open(reply.topic)) add({ text: `Opened ${reply.topic.title}. ${reply.topic.how}`, actions: reply.others.slice(0, 2).map(link) }); else choosePatient(reply.topic); }
        else add({ text: reply.topic.how, actions: [reply.topic, ...reply.others.slice(0, 1)].map(link) });
      }
    } catch (e) { add({ text: (e as Error).message }); } finally { setBusy(false); }
  }
  const ideas = [...(IDEAS[me?.role ?? "OUT"] ?? []), ...(me ? OTHER : [])];
  return (
    <motion.section role="dialog" aria-label="Guide" initial={{ opacity: 0, scale: 0.6, y: 40 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={{ opacity: 0, scale: 0.6, y: 40 }} transition={{ type: "spring", damping: 26, stiffness: 340 }} style={{ originX: 1, originY: 1 }}
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }} className="fixed bottom-4 right-4 z-40 flex h-[min(34rem,calc(100dvh-2rem))] w-[min(24rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-panel bg-surface text-ink shadow-[0_30px_80px_-20px_rgb(10_8_32/0.55)] ring-1 ring-line">
      <header className="flex items-center justify-between bg-deep py-2 pl-5 pr-2 text-white"><h2 className="text-lg">Guide</h2><button onClick={onClose} aria-label="Close the guide" className="press grid size-11 place-items-center rounded-full hover:bg-white/10"><X className="size-5" /></button></header>
      <div className="grow space-y-3 overflow-y-auto p-4" aria-live="polite">
        <p className="w-fit max-w-[88%] rounded-2xl rounded-bl-sm bg-glass px-4 py-2.5">{me ? `Hello ${me.first_name}. ` : "Hello. "}Where would you like to go, or what would you like to know about using Meridian?</p>
        {!lines.length && <ul className="flex flex-wrap gap-2">{ideas.map((i) => <li key={i}><button onClick={() => ask(i)} className="press min-h-9 rounded-full border border-haem/40 px-3.5 py-1.5 text-sm font-semibold text-haem hover:bg-haem-soft pointer-coarse:min-h-11">{i}</button></li>)}</ul>}
        {lines.map((l) => <motion.div key={l.id} initial={{ opacity: 0, y: 12, scale: 0.94 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: "spring", damping: 26, stiffness: 380 }} style={{ originX: l.mine ? 1 : 0 }} className={clsx("w-fit max-w-[88%] rounded-2xl px-4 py-2.5 [overflow-wrap:anywhere]", l.mine ? "ml-auto rounded-br-sm bg-action text-white" : l.urgent ? "rounded-bl-sm bg-danger-soft font-semibold text-danger" : "rounded-bl-sm bg-glass")}>
          {l.text}{!!l.actions?.length && <span className="mt-2 flex flex-wrap gap-2">{l.actions.map((a) => <button key={a.label} onClick={a.run} className="press inline-flex min-h-9 items-center gap-1.5 rounded-full border border-haem/40 bg-surface px-3 py-1 text-left text-sm font-semibold text-haem hover:bg-haem-soft pointer-coarse:min-h-11">{a.label}<ArrowRight className="size-3.5 shrink-0" aria-hidden /></button>)}</span>}</motion.div>)}
        {busy && <p role="status" aria-label="Thinking" className="typing flex w-fit gap-1.5 rounded-2xl rounded-bl-sm bg-glass px-4 py-4">{[0, 1, 2].map((i) => <span key={i} className="size-1.5 rounded-full bg-haem" />)}</p>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); ask(text); }} className="flex gap-2 border-t border-line p-3"><input ref={field} aria-label="Ask the guide" maxLength={200} value={text} onChange={(e) => setText(e.target.value)} placeholder="Open my records" className="min-h-11 grow rounded-lg border border-edge bg-surface px-3 placeholder:text-muted" /><button aria-label="Send" disabled={!text.trim() || busy} className="press grid size-11 shrink-0 place-items-center rounded-lg bg-action text-white hover:bg-action-hover disabled:opacity-55"><Send className="size-4" /></button></form>
    </motion.section>
  );
}

/** The help button in the corner. It knows every page; questions about health go to the copilot. */
export function Guide() {
  const { me, state } = useSession(), path = usePathname(), [open, setOpen] = useState(false), [lines, setLines] = useState<Line[]>([]), button = useRef<HTMLButtonElement>(null);
  const inside = path.startsWith("/app");
  if (state === "loading" || (inside && !me)) return null;
  const close = () => { setOpen(false); setTimeout(() => button.current?.focus({ preventScroll: true }), 50); };
  return (
    <>
      <AnimatePresence>{open && <Chat key="chat" me={me} lines={lines} setLines={setLines} onClose={close} />}</AnimatePresence>
      {!open && <motion.button ref={button} initial={{ scale: 0 }} animate={{ scale: 1 }} whileHover={{ scale: 1.08 }} whileTap={{ scale: 0.9 }} transition={{ type: "spring", damping: 16, stiffness: 320 }} onClick={() => setOpen(true)} aria-label="Open the guide" title="Guide"
        className={clsx("fixed right-4 z-30 grid size-14 place-items-center rounded-full bg-eosin-text text-white shadow-[0_12px_32px_-8px_rgb(171_35_88/0.7)] dark:bg-eosin dark:text-deep", inside ? path.endsWith("/copilot") ? "bottom-60 lg:bottom-44" : "bottom-28 lg:bottom-5" : "bottom-5")}><MessageCircleQuestion className="size-7" aria-hidden /></motion.button>}
    </>
  );
}

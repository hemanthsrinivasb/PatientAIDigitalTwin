"use client";
import { useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { Copy, Paperclip, Plus, RotateCcw, Send, Square, Trash2 } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useToast } from "@/components/toast";
import { Button, control, Empty, Loading, Notice } from "@/components/ui";
import { api, stream, upload } from "@/lib/api";
import { day, words } from "@/lib/format";
import { useHandoff } from "@/lib/handoff";
import { useAction, useCan, useGet, useMe } from "@/lib/session";
import type { ChatMessage, ChatSource } from "@/lib/types";

const STAGES: Record<string, string> = { starting: "Opening the record", searching: "Searching the record", writing: "Writing an answer", checking: "Checking every citation" };
const FOUND: Record<string, string> = { both: "Matches your words and their meaning", keywords: "Matches your words", meaning: "Close in meaning", topic: "On this topic" };
const IDEAS = ["Summarize the medical history", "Which medicines are current?", "How have the lab results changed?", "What follow-ups are due?"];

function Sources({ sources }: { sources: ChatSource[] }) {
  if (!sources.length) return null;
  return (
    <details className="mt-3 border-t border-line pt-2"><summary className="font-semibold text-haem">{sources.length} {sources.length === 1 ? "source" : "sources"}</summary>
      <ul className="mt-2 space-y-2">{sources.map((s) => <li key={s.ref} className="rounded-lg bg-glass px-3 py-2 text-sm"><b>{s.ref}. {s.document_name ?? s.title}</b>{s.pages && `, page ${s.pages}`}{s.date && `, ${day(s.date)}`}<p className="mt-0.5 whitespace-pre-line text-muted">{s.excerpt}</p></li>)}</ul></details>
  );
}
/** "Clinician-verified lab. date: 2026-06-08; name: HbA1c; value: 7.1; unit: %" as a heading and its details. */
function readable(source: ChatSource) {
  const body = source.excerpt.startsWith(`${source.title}. `) ? source.excerpt.slice(source.title.length + 2) : null;
  if (!body || source.type === "chunk") return { heading: source.document_name ?? source.title, rest: source.excerpt };
  const fields = new Map(body.split("; ").map((part) => { const at = part.indexOf(": "); return [part.slice(0, at), part.slice(at + 2)] as const; }));
  const main = ["name", "medicine", "diagnosis", "value", "unit", "dosage"].map((k) => fields.get(k)).filter(Boolean).join(" ");
  const rest = [...fields].filter(([k]) => k && !["date", "name", "medicine", "diagnosis", "value", "unit", "dosage"].includes(k)).map(([k, v]) => `${words(k)}: ${v}`).join(". ");
  return { heading: main || source.title, rest };
}
function Matches({ sources }: { sources: ChatSource[] }) {
  const row = (s: ChatSource) => { const { heading, rest } = readable(s); return (
    <li key={s.ref} className={clsx("rounded-xl px-4 py-3", /^Unverified|^Patient-confirmed/.test(s.title) || s.type === "chunk" ? "unverified" : "bg-glass")}>
      <p className="font-semibold">{heading}</p>{rest && <p className="whitespace-pre-line">{rest}</p>}<p className="text-sm text-muted">{[heading !== s.title && s.title, s.pages && `page ${s.pages}`, s.date && day(s.date), s.found_by && FOUND[s.found_by]].filter(Boolean).join(", ")}</p></li>); };
  return <div className="prose-records"><p className="mb-3">{sources.length === 1 ? "1 record matches" : `${sources.length} records match`} your question.</p><ul className="space-y-2">{sources.slice(0, 5).map(row)}</ul>
    {sources.length > 5 && <details className="mt-3"><summary className="font-semibold text-haem">Show {sources.length - 5} more</summary><ul className="mt-2 space-y-2">{sources.slice(5).map(row)}</ul></details>}</div>;
}
function Bubble({ message, onAgain }: { message: ChatMessage; onAgain?: () => void }) {
  const toast = useToast();
  if (message.role === "user") return <motion.div initial={{ opacity: 0, y: 14, scale: 0.9, x: 12 }} animate={{ opacity: 1, y: 0, scale: 1, x: 0 }} transition={{ type: "spring", damping: 20, stiffness: 300 }} style={{ originX: 1, originY: 1 }} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-action px-4 py-2.5 text-white">{message.content}</motion.div>;
  return (
    <motion.div initial={{ opacity: 0, y: 14, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: "spring", damping: 22, stiffness: 260 }} style={{ originX: 0, originY: 1 }} className="max-w-[92%]">
      {message.urgent && <div className="mb-3"><Notice tone="danger" title="This may be an emergency">{message.urgent}</Notice></div>}
      <div className="rounded-2xl rounded-bl-sm border border-line bg-surface px-4 py-3">
        {message.status === "RECORD_LISTING" ? <Matches sources={message.sources ?? []} />
          : <div className="prose-answer max-w-[70ch]"><Markdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]}>{message.content}</Markdown></div>}
        {!!message.warnings?.length && <ul className="mt-3 space-y-1 rounded-lg bg-warn-soft px-3 py-2 text-sm text-warn">{message.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
        {message.status !== "RECORD_LISTING" && <Sources sources={message.sources ?? []} />}
      </div>
      {message.message_id > 0 && <div className="mt-1 flex items-center gap-1 text-sm text-muted">
        <button className="flex min-h-9 items-center gap-1 rounded-lg px-2 hover:bg-surface pointer-coarse:min-h-11" onClick={() => navigator.clipboard.writeText(message.content).then(() => toast("Copied"))}><Copy className="size-4" />Copy</button>
        {onAgain && <button className="flex min-h-9 items-center gap-1 rounded-lg px-2 hover:bg-surface pointer-coarse:min-h-11" onClick={onAgain}><RotateCcw className="size-4" />Ask again</button>}
      </div>}
    </motion.div>
  );
}

export function Copilot({ patientId }: { patientId: number }) {
  const me = useMe(), can = useCan(), queries = useQueryClient(), toast = useToast();
  const status = useGet<{ model_configured: boolean; patient_allows_ai: boolean }>(`/copilot/status?patient_id=${patientId}`);
  const list = useGet<{ conversation_id: number; title: string }[]>(`/copilot/conversations?patient_id=${patientId}`);
  const [chat, setChat] = useState<number | null>(null), [messages, setMessages] = useState<ChatMessage[]>([]), [text, setText] = useState("");
  const [stage, setStage] = useState<string | null>(null), [loading, setLoading] = useState(false), [progress, setProgress] = useState<number | null>(null);
  const abort = useRef<AbortController | null>(null), end = useRef<HTMLDivElement>(null), file = useRef<HTMLInputElement>(null);
  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [messages, stage]);

  useHandoff("copilot", setText);

  async function open(id: number) {
    abort.current?.abort(); setChat(id); setLoading(true); setMessages([]);
    try { setMessages((await api<{ messages: ChatMessage[] }>(`/copilot/conversations/${id}`)).messages); } catch (e) { toast((e as Error).message, "error"); }
    setLoading(false);
  }
  const fresh = () => { abort.current?.abort(); setChat(null); setMessages([]); };
  const remove = useAction((id: number) => api(`/copilot/conversations/${id}`, "DELETE"), "Conversation deleted");

  async function ask(question: string) {
    question = question.trim();
    if (question.length < 2 || stage) return;
    const controller = abort.current = new AbortController();
    setText(""); setStage("starting");
    setMessages((all) => [...all, { message_id: -Date.now(), role: "user", content: question }]);
    let answer: ChatMessage = { message_id: 0, role: "assistant", content: "" };
    const show = (change: Partial<ChatMessage>) => { answer = { ...answer, ...change }; const next = answer; setMessages((all) => [...(all.at(-1)?.message_id === 0 ? all.slice(0, -1) : all), next]); };
    try {
      let id = chat;
      if (!id) { id = (await api<{ conversation_id: number }>("/copilot/conversations", "POST", { patient_id: patientId })).conversation_id; setChat(id); }
      let problem = "";
      await stream(`/copilot/conversations/${id}/messages`, { question }, (name, data) => {
        if (name === "stage") setStage(data.stage as string);
        if (name === "urgent") show({ urgent: data.message as string });
        if (name === "delta") show({ content: answer.content + data.text });
        if (name === "done") show(data as Partial<ChatMessage>);
        if (name === "error") problem = data.message as string;
      }, controller.signal);
      if (problem) throw new Error(problem);
    } catch (e) {
      if (!controller.signal.aborted) { toast((e as Error).message, "error"); setText(question); }
    }
    setStage(null);
    queries.invalidateQueries({ queryKey: [`/copilot/conversations?patient_id=${patientId}`] });
  }
  async function attach(chosen?: File) {
    if (!chosen) return;
    const form = new FormData(); form.set("file", chosen); form.set("type", "OTHER"); setProgress(0);
    try { await upload(`/patients/${patientId}/documents`, form, setProgress); toast("Attached to the record. Ask about it once it has been read, usually within a minute."); } catch (e) { toast((e as Error).message, "error"); }
    setProgress(null); if (file.current) file.current.value = "";
  }
  const lastQuestion = messages.findLast((m) => m.role === "user")?.content;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[14rem_minmax(0,1fr)]">
      <aside className="min-w-0 space-y-2">
        <Button variant="quiet" className="w-full" onClick={fresh}><Plus className="size-4" />New conversation</Button>
        <ul className="flex gap-1 overflow-x-auto lg:block lg:max-h-[60dvh] lg:overflow-y-auto">{list.data?.map((c) => (
          <li key={c.conversation_id} className={clsx("group flex shrink-0 items-center rounded-lg", chat === c.conversation_id ? "bg-haem-soft" : "hover:bg-surface")}>
            <button className="max-w-52 grow truncate px-3 py-2 text-left" onClick={() => open(c.conversation_id)}>{c.title}</button>
            <button aria-label={`Delete ${c.title}`} className="grid size-11 place-items-center text-muted opacity-0 focus-visible:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100" onClick={() => { remove.mutate(c.conversation_id); if (chat === c.conversation_id) fresh(); }}><Trash2 className="size-4" /></button></li>))}</ul>
      </aside>
      <div className="flex min-h-[calc(100dvh-13rem)] flex-col">
        {status.data && !(status.data.model_configured && status.data.patient_allows_ai) && (
          <div className="mb-4"><Notice tone="plain">{!status.data.model_configured ? "No language model is set up, so the copilot lists the matching records instead of writing an answer." : <>Answers list the matching records, because {me.patient_id === patientId ? "you have" : "the patient has"} not allowed records to go to an external language model. {me.patient_id === patientId && <Link href="/app/consent" className="font-semibold underline">Change this under Consent</Link>}</>}</Notice></div>)}
        <div className="grow space-y-5" aria-live="polite">
          {loading ? <Loading /> : !messages.length && (
            <div className="pt-[4vh]"><h2 className="wide max-w-[14ch] text-[clamp(2.2rem,5vw,4rem)] leading-[0.98]">Ask about {me.patient_id === patientId ? "your" : "this patient's"} record</h2><div className="mt-2"><Empty>Every answer points to the document or visit it came from. If the record does not say, the copilot tells you so.</Empty></div>
              <div className="mt-5 flex flex-wrap gap-2">{IDEAS.map((q) => <button key={q} onClick={() => ask(q)} className="press min-h-11 rounded-full border border-haem/40 bg-surface px-4 py-2 font-semibold text-haem hover:bg-haem-soft">{q}</button>)}</div></div>)}
          {messages.map((m, i) => (m.content || m.urgent) && <Bubble key={`${i}-${m.role}`} message={m} onAgain={i === messages.length - 1 && !stage && lastQuestion ? () => ask(lastQuestion) : undefined} />)}
          <AnimatePresence>{stage && !messages.at(-1)?.content.length || (stage && messages.at(-1)?.role === "user") ? (
            <motion.div role="status" initial={{ opacity: 0, y: 10, scale: 0.95 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, scale: 0.95 }} style={{ originX: 0 }} className="flex w-fit items-center gap-3 rounded-2xl rounded-bl-sm border border-line bg-surface py-2 pl-2 pr-4 text-muted">
              <svg viewBox="0 0 32 32" className="size-8 animate-[spin_6s_linear_infinite]" fill="none" stroke="var(--color-haem)" strokeWidth="1.6" aria-hidden>{[13, 8, 3].map((rx, i) => <ellipse key={rx} className="breathe" style={{ animationDelay: `${i * 0.25}s` }} cx="16" cy="16" rx={rx} ry="13" />)}</svg>
              <AnimatePresence mode="wait"><motion.span key={stage} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}>{STAGES[stage ?? "starting"] ?? words(stage)}</motion.span></AnimatePresence>
              <span aria-hidden className="typing flex gap-1">{[0, 1, 2].map((i) => <span key={i} className="size-1.5 rounded-full bg-haem" />)}</span></motion.div>) : null}</AnimatePresence>
          <div ref={end} />
        </div>
        <form className="sticky bottom-24 mt-6 rounded-[1.75rem] bg-surface p-2 shadow-[0_24px_60px_-24px_rgb(10_8_32/0.5)] ring-1 ring-line focus-within:ring-2 focus-within:ring-haem lg:bottom-4" onSubmit={(e) => { e.preventDefault(); ask(text); }}>
          {progress !== null && <p className="px-2 pb-1 text-sm text-muted">Attaching, {Math.round(progress * 100)}%</p>}
          <div className="flex items-end gap-2">
            {can("records.write") && <><button type="button" aria-label="Attach a document to the record" className="grid size-11 place-items-center rounded-lg text-haem hover:bg-haem-soft" onClick={() => file.current?.click()}><Paperclip className="size-5" /></button><input ref={file} type="file" className="sr-only" tabIndex={-1} aria-label="Attachment" accept=".pdf,.docx,.png,.jpg,.jpeg" onChange={(e) => attach(e.target.files?.[0])} /></>}
            <textarea aria-label="Your question" rows={1} maxLength={1000} value={text} placeholder="Ask about the record" onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(text); } }} className={clsx(control, "max-h-40 resize-none border-transparent! ring-0!")} />
            {stage ? <Button aria-label="Stop" onClick={() => abort.current?.abort()}><Square className="size-4" /></Button> : <Button type="submit" aria-label="Ask" disabled={text.trim().length < 2}><Send className="size-4" /></Button>}
          </div>
        </form>
        <p className="mt-2 text-center text-sm text-muted">The copilot does not diagnose. In an emergency, call your local emergency number.</p>
      </div>
    </div>
  );
}

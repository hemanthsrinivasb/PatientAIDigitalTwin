"use client";
import clsx from "clsx";
import { ChevronLeft, ChevronRight, CircleAlert, LoaderCircle, X } from "lucide-react";
import { animate, motion, useInView } from "motion/react";
import { Dialog as Radix, Switch as RadixSwitch } from "radix-ui";
import { Children, cloneElement, isValidElement, useEffect, useId, useRef } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import { useStill } from "@/lib/motion";
import type { Paged } from "@/lib/types";
import { Words } from "./words";

const VARIANTS = {
  primary: "bg-action text-white hover:bg-action-hover",
  quiet: "bg-surface text-ink ring-1 ring-inset ring-line hover:ring-haem",
  ghost: "text-haem hover:bg-haem-soft",
  danger: "text-danger ring-1 ring-inset ring-danger/40 hover:bg-danger-soft",
};
type ButtonProps = React.ComponentProps<"button"> & { variant?: keyof typeof VARIANTS; busy?: boolean; small?: boolean };
export const buttonClass = (variant: keyof typeof VARIANTS = "primary", small = false) => clsx(
  "press inline-flex items-center justify-center gap-2 rounded-xl font-semibold disabled:opacity-55",
  small ? "min-h-9 px-3.5 py-1.5 text-sm pointer-coarse:min-h-11" : "min-h-12 px-5 py-2.5", VARIANTS[variant]);
export function Button({ variant = "primary", busy, small, className, children, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button type={type} disabled={disabled || busy} aria-busy={busy} className={clsx(buttonClass(variant, small), variant === "primary" && !small && "magnet", className)} {...rest}>
      {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />}{children}
    </button>
  );
}

export const control = "w-full min-h-12 rounded-xl border border-edge/70 bg-surface px-3.5 py-2.5 text-ink transition-[border-color,box-shadow] placeholder:text-muted hover:border-haem focus:border-haem focus:outline-none focus:ring-4 focus:ring-haem/20 aria-invalid:border-danger disabled:bg-glass";
/** Label, hint and error wired to one control for screen readers. */
export function Field({ label, hint, error, children, className }: { label: string; hint?: string; error?: string; children: React.ReactElement; className?: string }) {
  const id = useId();
  const notes = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block font-semibold">{label}</label>
      {isValidElement(children) && cloneElement(children as React.ReactElement<Record<string, unknown>>, { id, "aria-invalid": !!error || undefined, "aria-describedby": notes })}
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-sm text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="mt-1 text-sm font-semibold text-danger">{error}</p>}
    </div>
  );
}
export const Input = ({ className, ...p }: React.ComponentProps<"input">) => <input className={clsx(control, className)} {...p} />;
export const Textarea = ({ className, ...p }: React.ComponentProps<"textarea">) => <textarea className={clsx(control, "min-h-24", className)} {...p} />;
export const Select = ({ className, ...p }: React.ComponentProps<"select">) => <select className={clsx(control, "pr-8", className)} {...p} />;

export function Switch({ label, ...p }: { label: string; checked: boolean; disabled?: boolean; onCheckedChange: (on: boolean) => void }) {
  return (
    <RadixSwitch.Root aria-label={label} className="press relative h-7 w-12 shrink-0 rounded-full bg-edge data-[state=checked]:bg-action disabled:opacity-50 pointer-coarse:my-2" {...p}>
      <RadixSwitch.Thumb className="block size-5 translate-x-1 rounded-full bg-white shadow transition-transform duration-500 ease-spring data-[state=checked]:translate-x-6" />
    </RadixSwitch.Root>
  );
}

const TONES = { plain: "bg-haem-soft text-ink", ok: "bg-ok-soft text-ok", warn: "bg-warn-soft text-warn", danger: "bg-danger-soft text-danger", eosin: "bg-eosin-soft text-eosin-text" };
export type Tone = keyof typeof TONES;
export function Badge({ tone = "plain", children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={clsx("inline-flex h-fit items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-0.5 text-sm font-semibold", TONES[tone])}>{children}</span>;
}
export function toneOf(status?: string | null): Tone {
  if (!status) return "plain";
  if (["APPROVED", "ACTIVE", "COMPLETED", "GRANTED", "SUCCEEDED", "VERIFIED", "OK", "SIGNED", "ACCEPTED", "SENT"].includes(status)) return "ok";
  if (["PENDING", "QUEUED", "RUNNING", "WARNING", "NEEDS_TRANSCRIPT", "PAST", "HIGH", "PROCESSING", "WAITING"].includes(status)) return "warn";
  if (["REJECTED", "FAILED", "REVOKED", "DOWN", "URGENT", "EXPIRED", "DECLINED"].includes(status)) return "danger";
  return "plain";
}

export function PageHead({ title, children, lead, big, icon }: { title: string; lead?: React.ReactNode; children?: React.ReactNode; big?: boolean; icon?: React.ReactNode }) {
  return (
    <header className={clsx("mb-8 flex flex-wrap items-end justify-between gap-x-8 gap-y-5", children && !lead && !big && "lg:pt-7")}>
      <div className="flex items-center gap-4">{icon}<div><h1 className={big ? "text-[clamp(2.5rem,6vw,4.75rem)] leading-[0.98] lg:pr-40" : "text-[clamp(2rem,4vw,3rem)]"}><Words>{title}</Words></h1>{lead && <p className="mt-3 max-w-[58ch] text-lg text-muted">{lead}</p>}</div></div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </header>
  );
}
/** "Results over time" to "results-over-time": the address of a section, used by the guide. */
export const slug = (title: string) => title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
/** "panel" stands out from the page; "plain" is separated by a rule only, for supporting content. */
export function Section({ title, action, children, className, id, plain }: { id?: string; title?: string; action?: React.ReactNode; children: React.ReactNode; className?: string; plain?: boolean }) {
  return (
    <section id={id ?? (title && slug(title))} className={clsx("enter min-w-0 scroll-mt-20", plain ? "border-t border-ink/20 pt-5" : "glow rounded-panel bg-surface p-5 sm:p-7", className)}>
      {(title || action) && <div className="mb-5 flex flex-wrap items-center justify-between gap-2"><h2 className="text-xl">{title}</h2>{action}</div>}
      {children}
    </section>
  );
}
export function Empty({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="flex items-start gap-3 py-2 text-muted">
      <svg viewBox="0 0 28 28" className="globe mt-0.5 size-9 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden><ellipse cx="14" cy="14" rx="12" ry="12" opacity=".5" /><ellipse cx="14" cy="14" rx="6.5" ry="12" opacity=".5" /><ellipse cx="14" cy="14" rx="2" ry="12" stroke="var(--color-eosin)" /></svg>
      <div className="flex flex-col items-start gap-3"><p className="max-w-[60ch]">{children}</p>{action}</div>
    </div>
  );
}
export function Notice({ tone = "warn", title, children }: { tone?: Tone; title?: string; children?: React.ReactNode }) {
  return (
    <div role={tone === "danger" ? "alert" : undefined} className={clsx("flex gap-3 rounded-2xl px-4 py-3.5", TONES[tone])}>
      <CircleAlert className="mt-0.5 size-5 shrink-0" aria-hidden /><div>{title && <p className="font-semibold">{title}</p>}{children}</div>
    </div>
  );
}
export function Loading({ rows = 3 }: { rows?: number }) {
  return <div role="status" aria-label="Loading" className="space-y-3">{Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton h-14 rounded-2xl" style={{ animationDelay: `${i * 0.12}s`, opacity: 1 - i * 0.12 }} />)}</div>;
}
/** One place for the loading, error and ready states of a request. */
export function Load<T>({ query, children, rows }: { query: UseQueryResult<T>; children: (data: T) => React.ReactNode; rows?: number }) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.isError) return (
    <Notice tone="danger" title={query.error.message}><Button small variant="quiet" className="mt-2" busy={query.isFetching} onClick={() => query.refetch()}>Try again</Button></Notice>
  );
  return <Loading rows={rows} />;
}
export function Pager({ page, onChange }: { page: Paged<unknown>; onChange: (offset: number) => void }) {
  if (page.total <= page.limit) return null;
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center justify-between">
      <Button small variant="quiet" disabled={page.offset === 0} onClick={() => onChange(Math.max(0, page.offset - page.limit))}><ChevronLeft className="size-4" />Previous</Button>
      <p className="text-sm text-muted">{page.offset + 1} to {Math.min(page.offset + page.limit, page.total)} of {page.total}</p>
      <Button small variant="quiet" disabled={page.offset + page.limit >= page.total} onClick={() => onChange(page.offset + page.limit)}>Next<ChevronRight className="size-4" /></Button>
    </nav>
  );
}
export function Tabs<T extends string>({ value, options, onChange, label }: { value: T; options: [T, string][]; onChange: (value: T) => void; label: string }) {
  const id = useId();
  return (
    <div role="group" aria-label={label} className="mb-6 flex w-fit max-w-full gap-0.5 overflow-x-auto rounded-full bg-haem-soft/70 p-1 [scrollbar-width:none]">
      {options.map(([key, text]) => (
        <button key={key} aria-pressed={value === key} onClick={() => onChange(key)} className={clsx("press relative min-h-11 shrink-0 whitespace-nowrap rounded-full px-4 py-2 font-semibold", value === key ? "text-white" : "text-muted hover:text-ink")}>
          {value === key && <motion.span layoutId={id} transition={{ type: "spring", damping: 28, stiffness: 380 }} className="absolute inset-0 rounded-full bg-action" />}<span className="relative">{text}</span>
        </button>
      ))}
    </div>
  );
}
export function Modal({ open, onClose, title, description, children, wide }: { open: boolean; onClose: () => void; title: string; description?: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <Radix.Root open={open} onOpenChange={(on) => !on && onClose()}>
      <Radix.Portal>
        <Radix.Overlay asChild><motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="fixed inset-0 z-40 bg-deep/60 backdrop-blur-sm" /></Radix.Overlay>
        <Radix.Content asChild {...(description ? {} : { "aria-describedby": undefined })}>
          <motion.div initial={{ opacity: 0, y: 36, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: "spring", damping: 28, stiffness: 300 }}
            className={clsx("fixed inset-x-0 bottom-0 z-50 max-h-[92dvh] overflow-y-auto rounded-t-panel bg-surface p-6 sm:inset-0 sm:m-auto sm:h-fit sm:rounded-panel sm:p-8", wide ? "sm:max-w-3xl" : "sm:max-w-lg")}>
            <div className="mb-4 flex items-start justify-between gap-4">
              <div><Radix.Title className="text-2xl">{title}</Radix.Title>{description && <Radix.Description className="mt-1 text-muted">{description}</Radix.Description>}</div>
              <Radix.Close aria-label="Close" className="press -m-2 grid size-11 place-items-center rounded-full text-muted hover:bg-haem-soft hover:text-ink"><X className="size-5" /></Radix.Close>
            </div>
            {children}
          </motion.div>
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  );
}

/** A number that counts up from zero when it first comes into view. */
export function CountUp({ value, className }: { value: number | null | undefined; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null), seen = useInView(ref, { once: true }), still = useStill();
  useEffect(() => {
    const el = ref.current;
    if (!el || value == null) return;
    if (still || !seen) { el.textContent = seen || still ? value.toLocaleString() : "0"; return; }
    const run = animate(0, value, { duration: Math.min(1.4, 0.5 + value / 400), ease: [0.2, 0.8, 0.3, 1], onUpdate: (n) => { el.textContent = Math.round(n).toLocaleString(); } });
    return () => run.stop();
  }, [value, seen, still]);
  return <span ref={ref} className={clsx("tabular-nums", className)}>{value == null ? "–" : value.toLocaleString()}</span>;
}

/** A tick inside a circle that draws itself. */
export function Tick({ className }: { className?: string }) {
  return <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><circle cx="12" cy="12" r="10" opacity=".35" /><path d="m7.5 12.5 3 3 6-6.5" className="tick-draw" /></svg>;
}

/** Wide table on a computer; one card per row on a phone. Cells get their column name from the header. */
export function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  const rows = Children.map(children, (row) => {
    if (!isValidElement<{ children?: React.ReactNode }>(row)) return row;
    let i = 0;
    const cells = Children.map(row.props.children, (cell) => isValidElement(cell) ? cloneElement(cell as React.ReactElement<Record<string, unknown>>, { "data-label": head[i++] ?? "" }) : cell);
    return cloneElement(row, {}, cells);
  });
  return <div className="stack-table -mx-5 overflow-x-auto px-5 sm:-mx-7 sm:px-7 max-sm:mx-0 max-sm:px-0"><table className="w-full min-w-[42rem] text-left"><thead><tr className="border-b border-line text-sm text-muted">{head.map((h, i) => <th key={i} scope="col" className="py-2 pr-4 font-semibold">{h}</th>)}</tr></thead><tbody className="divide-y divide-line [&_td]:py-2.5 [&_td]:pr-4 [&_td]:align-top">{rows}</tbody></table></div>;
}

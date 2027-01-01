"use client";
import { StageHome } from "@/components/stage-home";
import clsx from "clsx";
import { Banknote, Bike, Check, ClipboardCheck, House, PackageCheck, QrCode, ShoppingBag } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { Badge, Button, Empty, Field, Input, Load, Modal, Notice, PageHead, Pager, Section, Tabs, Textarea, Tick, type Tone } from "@/components/ui";
import { api } from "@/lib/api";
import { day, moment, words } from "@/lib/format";
import { useAction, useGet } from "@/lib/session";
import type { Paged } from "@/lib/types";

interface Available { medication_id: number; medicine: string; dosage: string | null; frequency: string | null; instructions: string | null; issued_date: string; days_left: number }
interface Order {
  order_id: number; patient: string; status: string; address: string; phone: string; note: string | null; payment_method: "ON_DELIVERY" | "UPI_DEMO"; payment_status: "DUE" | "RECEIVED"; total: string | null; created_at: string;
  items: { medicine: string; dosage: string | null; frequency: string | null; instructions: string | null; days: number; issued_date: string; doctor: string | null }[]; events: { status: string; note: string | null; at: string }[];
}
const STEPS = [["PLACED", "Placed", ShoppingBag], ["ACCEPTED", "Accepted", ClipboardCheck], ["PACKED", "Packed", PackageCheck], ["OUT_FOR_DELIVERY", "On its way", Bike], ["DELIVERED", "Delivered", House]] as const;
const money = (total: string) => new Intl.NumberFormat(undefined, { style: "currency", currency: "INR" }).format(+total);

function Tracker({ order }: { order: Order }) {
  const at = STEPS.findIndex(([s]) => s === order.status), last = order.events.at(-1);
  if (at < 0) return <Notice tone={order.status === "DECLINED" ? "eosin" : "plain"} title={order.status === "DECLINED" ? "The pharmacy could not accept this order" : "Cancelled"}>{last?.note}</Notice>;
  return (
    <ol className="relative grid grid-cols-5" aria-label="Progress of the order">
      <li aria-hidden className="absolute inset-x-[10%] top-5 h-1 rounded-full bg-line"><motion.span className="block h-full origin-left rounded-full bg-ok" initial={{ scaleX: 0 }} animate={{ scaleX: at / (STEPS.length - 1) }} transition={{ type: "spring", damping: 24, stiffness: 90 }} /></li>
      {STEPS.map(([key, label, Icon], i) => { const event = order.events.find((e) => e.status === key), done = i <= at; return (
        <li key={key} aria-current={i === at ? "step" : undefined} className="relative flex flex-col items-center gap-1.5 text-center">
          <motion.span initial={{ scale: 0.6 }} animate={{ scale: 1 }} transition={{ delay: done ? i * 0.12 : 0, type: "spring", damping: 14, stiffness: 260 }} className={clsx("grid size-11 place-items-center rounded-full border-2 transition-colors duration-500", done ? "border-ok bg-ok text-surface" : "border-line bg-surface text-muted")}>{i < at || order.status === "DELIVERED" ? <Check className="size-5" aria-hidden /> : <Icon className={clsx("size-5", i === at && "nudge")} aria-hidden />}</motion.span>
          <span className={clsx("text-sm leading-tight", done ? "font-semibold" : "text-muted")}>{label}<span className="sr-only">{done ? ", done" : ", not yet"}</span>{event && <span className="block font-normal text-muted max-sm:hidden">{moment(event.at)}</span>}</span></li>); })}
    </ol>
  );
}
function Items({ items, doctor }: { items: Order["items"]; doctor?: boolean }) {
  return <ul className="space-y-2">{items.map((m, i) => <li key={i} className="rounded-lg bg-glass px-3.5 py-2.5"><b>{m.medicine} {m.dosage}</b>, {m.days} days<br /><span className="text-muted">{m.frequency}{m.instructions && `. ${m.instructions}`}</span>{doctor && <span className="block text-sm text-muted">Prescribed by {m.doctor ?? "a doctor"}, {day(m.issued_date)}</span>}</li>)}</ul>;
}
function Payment({ order }: { order: Order }) {
  if (!order.total) return <p className="text-muted">The pharmacy tells you the price when it accepts the order.</p>;
  if (order.payment_status === "RECEIVED") return <p className="flex items-center gap-2 font-semibold text-ok"><Tick className="size-6" />{money(order.total)} received</p>;
  if (order.payment_method === "ON_DELIVERY") return <p className="flex items-center gap-2"><Banknote className="size-5 text-haem" aria-hidden /><span><b>{money(order.total)}</b>, pay when it is delivered</span></p>;
  return (
    <div className="flex flex-wrap items-center gap-4">
      {/* Plain text on purpose: a payment address here could take real money. */}
      <motion.div initial={{ opacity: 0, scale: 0.85 }} animate={{ opacity: 1, scale: 1 }} className="relative rounded-xl bg-white p-3"><QRCodeSVG value={`DEMO ONLY. Meridian order ${order.order_id}. This is not a payment request.`} size={132} fgColor="#17143a" title="Demo QR code, not for payment" /><span className="absolute inset-x-0 top-1/2 mx-auto w-fit -translate-y-1/2 -rotate-12 rounded bg-alert px-2.5 py-0.5 font-bold text-white">DEMO</span></motion.div>
      <div className="max-w-[34ch]"><p><b className="font-display text-2xl">{money(order.total)}</b></p><p className="font-semibold">Demo UPI code, do not pay</p><p className="text-sm text-muted">It takes no money. The pharmacist marks the payment as received.</p></div></div>
  );
}

function OrderForm({ items, onClose }: { items: Available[]; onClose: () => void }) {
  const usable = items.filter((m) => m.days_left > 0), [days, setDays] = useState<Record<number, number>>({}), [pay, setPay] = useState<"ON_DELIVERY" | "UPI_DEMO">("ON_DELIVERY");
  const chosen = Object.entries(days).map(([id, n]) => ({ medication_id: +id, days: n }));
  const send = useAction((f: FormData) => api("/medicine-orders", "POST", { items: chosen, address: f.get("address"), phone: f.get("phone"), note: f.get("note") || null, payment_method: pay }), "Order placed");
  const flip = (m: Available) => setDays((d) => { const next = { ...d }; if (m.medication_id in next) delete next[m.medication_id]; else next[m.medication_id] = Math.min(30, m.days_left); return next; });
  return (
    <Modal open wide onClose={onClose} title="Order medicines" description="Only medicines a doctor prescribed for you here in the past year.">
      <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); send.mutate(new FormData(e.currentTarget), { onSuccess: onClose }); }}>
        <fieldset><legend className="mb-2 font-semibold">Medicines</legend><ul className="space-y-2">{usable.map((m) => { const on = m.medication_id in days; return (
          <li key={m.medication_id} className={clsx("rounded-lg border px-3.5 py-2.5 transition-colors", on ? "border-haem bg-haem-soft/50" : "border-line")}>
            <label className="flex cursor-pointer items-start gap-3"><input type="checkbox" checked={on} onChange={() => flip(m)} className="mt-1 size-5 accent-haem" /><span><b>{m.medicine} {m.dosage}</b><br /><span className="text-sm text-muted">{m.frequency}. {m.days_left} days left on the prescription of {day(m.issued_date)}.</span></span></label>
            <AnimatePresence initial={false}>{on && <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden"><Field label={`Days of ${m.medicine}`} className="max-w-48 p-1 pl-8 pt-2"><Input type="number" min={1} max={m.days_left} required value={days[m.medication_id] || ""} onChange={(e) => setDays({ ...days, [m.medication_id]: +e.target.value })} /></Field></motion.div>}</AnimatePresence></li>); })}</ul></fieldset>
        <div className="grid gap-4 sm:grid-cols-2"><Field label="Delivery address" className="sm:col-span-2"><Textarea name="address" required minLength={10} maxLength={500} autoComplete="street-address" /></Field><Field label="Phone"><Input name="phone" type="tel" required minLength={7} autoComplete="tel" /></Field><Field label="Note for the pharmacy (optional)"><Input name="note" maxLength={500} /></Field></div>
        <fieldset><legend className="mb-2 font-semibold">Payment</legend><div className="grid gap-2 sm:grid-cols-2">{([["ON_DELIVERY", "Pay on delivery", "Cash or card at your door", Banknote], ["UPI_DEMO", "UPI QR code", "Demo code, takes no money", QrCode]] as const).map(([k, label, text, Icon]) => <label key={k} className={clsx("press flex cursor-pointer items-center gap-3 rounded-lg border px-4 py-3 has-focus-visible:outline-3 has-focus-visible:outline-eosin", pay === k ? "border-haem bg-haem-soft" : "border-line")}><input type="radio" name="pay" className="sr-only" checked={pay === k} onChange={() => setPay(k)} /><Icon className="size-6 text-haem" aria-hidden /><span><b>{label}</b><br /><span className="text-sm text-muted">{text}</span></span></label>)}</div></fieldset>
        <Button type="submit" busy={send.isPending} disabled={!chosen.length}>Place order</Button></form>
    </Modal>
  );
}
function OrderCard({ order }: { order: Order }) {
  const [sure, setSure] = useState(false), cancel = useAction(() => api(`/medicine-orders/${order.order_id}/cancel`, "POST"), "Order cancelled");
  return (
    <motion.li layout initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ type: "spring", damping: 28, stiffness: 260 }} className="space-y-5 rounded-panel bg-surface p-5 sm:p-7">
      <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-2xl">Order {order.order_id}</h2><span className="text-sm text-muted">{moment(order.created_at)}</span></div>
      <Tracker order={order} />
      <div className="grid gap-5 md:grid-cols-2"><Items items={order.items} /><div className="space-y-3"><p className="text-sm text-muted">To {order.address}, {order.phone}</p>{!["DECLINED", "CANCELLED"].includes(order.status) && <Payment order={order} />}</div></div>
      {["PLACED", "ACCEPTED"].includes(order.status) && order.payment_status === "DUE" && (sure ? <Button small variant="danger" busy={cancel.isPending} onClick={() => cancel.mutate()}>Yes, cancel this order</Button> : <Button small variant="ghost" onClick={() => setSure(true)}>Cancel order</Button>)}
    </motion.li>
  );
}
export function MedicineOrders() {
  const [offset, setOffset] = useState(0), [open, setOpen] = useState(false), items = useGet<Available[]>("/medicine-orders/available"), orders = useGet<Paged<Order>>(`/medicine-orders?limit=10&offset=${offset}`, { refetchInterval: 20_000 });
  const usable = items.data?.some((m) => m.days_left > 0);
  return <><PageHead title="Medicine orders" lead="Order what your doctor prescribed and follow it to your door."><Button disabled={!usable} onClick={() => setOpen(true)}><ShoppingBag className="size-4" />Order medicines</Button></PageHead>
    {items.data && !usable && <div className="mb-5"><Notice tone="plain">{items.data.length ? "Everything on your prescriptions is already ordered. Ask your doctor for a new prescription." : "You can order once a doctor has issued you a prescription here."}</Notice></div>}
    <Load query={orders}>{(p) => p.items.length ? <><ul className="space-y-5">{p.items.map((o) => <OrderCard key={o.order_id} order={o} />)}</ul><Pager page={p} onChange={setOffset} /></> : <Empty>No orders yet.</Empty>}</Load>
    {open && items.data && <OrderForm items={items.data} onClose={() => setOpen(false)} />}</>;
}

// ---- the pharmacist's side ----
const NEXT: Record<string, [string, string]> = { ACCEPTED: ["PACKED", "Mark as packed"], PACKED: ["OUT_FOR_DELIVERY", "Send out for delivery"], OUT_FOR_DELIVERY: ["DELIVERED", "Mark as delivered"] };
const TONE: Record<string, Tone> = { PLACED: "warn", DELIVERED: "ok", DECLINED: "danger" };
function DeskCard({ order }: { order: Order }) {
  const [asking, setAsking] = useState<"ACCEPTED" | "DECLINED" | null>(null), [value, setValue] = useState("");
  const move = useAction((b: { status: string; total?: string; reason?: string }) => api(`/medicine-orders/${order.order_id}/status`, "POST", b), "Order updated"), paid = useAction(() => api(`/medicine-orders/${order.order_id}/payment-received`, "POST"), "Payment recorded");
  const next = NEXT[order.status], due = order.total && order.payment_status === "DUE" && !["DECLINED", "CANCELLED"].includes(order.status);
  return (
    <motion.li layout initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, scale: 0.96 }} transition={{ type: "spring", damping: 28, stiffness: 260 }} className="space-y-4 rounded-panel bg-surface p-5 sm:p-7">
      <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-2xl">Order {order.order_id}, {order.patient}</h2><span className="flex items-center gap-2"><span className="text-sm text-muted">{moment(order.created_at)}</span><Badge tone={TONE[order.status] ?? "plain"}>{words(order.status)}</Badge></span></div>
      <div className="grid gap-4 md:grid-cols-2"><Items items={order.items} doctor /><dl className="space-y-2"><div><dt className="text-sm text-muted">Deliver to</dt><dd className="whitespace-pre-line">{order.address}<br />{order.phone}</dd></div>{order.note && <div><dt className="text-sm text-muted">Note</dt><dd>{order.note}</dd></div>}<div><dt className="text-sm text-muted">Payment</dt><dd>{order.payment_method === "UPI_DEMO" ? "UPI (demo)" : "On delivery"}{order.total && <>, <b>{money(order.total)}</b>, {order.payment_status === "DUE" ? "not received" : "received"}</>}</dd></div></dl></div>
      <div className="flex flex-wrap gap-2">{order.status === "PLACED" && <><Button small onClick={() => { setValue(""); setAsking("ACCEPTED"); }}>Accept</Button><Button small variant="danger" onClick={() => { setValue(""); setAsking("DECLINED"); }}>Decline</Button></>}{next && <Button small busy={move.isPending} onClick={() => move.mutate({ status: next[0] })}>{next[1]}</Button>}{due && <Button small variant="quiet" busy={paid.isPending} onClick={() => paid.mutate()}>Payment received</Button>}</div>
      <Modal open={!!asking} onClose={() => setAsking(null)} title={asking === "ACCEPTED" ? "Accept this order" : "Decline this order"}><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); move.mutate(asking === "ACCEPTED" ? { status: "ACCEPTED", total: value } : { status: "DECLINED", reason: value }, { onSuccess: () => setAsking(null) }); }}>
        {asking === "ACCEPTED" ? <Field label="Total to pay, in rupees"><Input type="number" min="0.01" max="1000000" step="0.01" required value={value} onChange={(e) => setValue(e.target.value)} /></Field> : <Field label="Reason, shown to the patient"><Textarea required maxLength={500} value={value} onChange={(e) => setValue(e.target.value)} /></Field>}
        <Button type="submit" busy={move.isPending} variant={asking === "DECLINED" ? "danger" : "primary"}>{asking === "ACCEPTED" ? "Accept order" : "Decline order"}</Button></form></Modal>
    </motion.li>
  );
}
export function PharmacyDesk() {
  const [view, setView] = useState<"open" | "all">("open"), [offset, setOffset] = useState(0), query = useGet<Paged<Order>>(`/medicine-orders?limit=20&offset=${offset}${view === "open" ? "&open=true" : ""}`, { refetchInterval: 20_000 });
  return <><StageHome role="pharmacist" title="Medicine orders" lead="You see the order and what was prescribed for it, not the health record." /><Tabs label="Show" value={view} onChange={(v) => { setView(v); setOffset(0); }} options={[["open", "Open"], ["all", "All"]]} />
    <Load query={query}>{(p) => p.items.length ? <><ul className="space-y-5"><AnimatePresence>{p.items.map((o) => <DeskCard key={o.order_id} order={o} />)}</AnimatePresence></ul><Pager page={p} onChange={setOffset} /></> : <Section><Empty>{view === "open" ? "No open orders. New ones appear here by themselves." : "No orders yet."}</Empty></Section>}</Load></>;
}

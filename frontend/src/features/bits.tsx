"use client";
import clsx from "clsx";
import { ArrowDownRight, ArrowUpRight, BadgeCheck, CircleDashed } from "lucide-react";
import { CartesianGrid, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { day } from "@/lib/format";
import type { Item, Series, Source } from "@/lib/types";

export function Verified({ on }: { on: boolean }) {
  return on ? <span className="inline-flex items-center gap-1 text-sm font-semibold text-haem"><BadgeCheck className="size-4" aria-hidden />Verified</span>
    : <span className="inline-flex items-center gap-1 text-sm text-muted"><CircleDashed className="size-4" aria-hidden />Not verified</span>;
}
export function SourceLine({ source, when }: { source: Source; when?: string | null }) {
  return <span className="text-sm text-muted">{source.label ?? "Unknown source"}{(when ?? source.date) ? `, ${day(when ?? source.date)}` : ""}</span>;
}
export function detailText(details: Item["details"], keys: string[]) {
  return keys.map((k) => details[k]).filter(Boolean).join(" ");
}
/** Facts as rows: solid edge when verified, dashed when not. */
export function ItemList({ items, keys = [], none, action }: { items: Item[]; keys?: string[]; none: string; action?: (item: Item) => React.ReactNode }) {
  if (!items.length) return <p className="text-muted">{none}</p>;
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={item.id} className={clsx("rounded-lg px-3.5 py-2.5", item.verified ? "border border-line border-l-[3px] border-l-haem" : "unverified")}>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3">
            <p className="font-semibold">{item.name} <span className="font-normal">{detailText(item.details, keys)}</span></p><Verified on={item.verified} />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2"><SourceLine source={item.source} when={item.observed_on} />{action?.(item)}</div>
        </li>
      ))}
    </ul>
  );
}
export function Change({ series }: { series: Series }) {
  if (!series.change) return null;
  const Icon = series.change > 0 ? ArrowUpRight : ArrowDownRight;
  return <span className="inline-flex items-center text-sm text-muted"><Icon className="size-4" aria-hidden /><span className="sr-only">{series.change > 0 ? "Up" : "Down"}</span>{Math.abs(series.change)}</span>;
}
export function Outside({ value }: { value: "high" | "low" | null }) {
  return value ? <span className="rounded bg-eosin-soft px-1.5 py-0.5 text-sm font-semibold text-eosin-text">{value === "high" ? "Above range" : "Below range"}</span> : null;
}
export function TrendChart({ series }: { series: Series }) {
  const data = series.points.filter((p) => p.date).map((p) => ({ ...p, time: new Date(`${p.date}T00:00:00`).getTime() }));
  const range = [...series.points].reverse().find((p) => p.range)?.range;
  const values = [...data.map((d) => d.value), ...(range ?? [])];
  const [low, high] = [Math.min(...values), Math.max(...values)];
  // Four or so round steps: 1, 2 or 5 times a power of ten.
  const rough = (high - low || high * 0.2 || 1) / 4, power = 10 ** Math.floor(Math.log10(rough)), step = [1, 2, 5, 10].find((m) => m * power >= rough)! * power;
  const first = Math.max(0, Math.floor(low / step - 0.2) * step), last = Math.ceil(high / step + 0.2) * step;
  const ticks = Array.from({ length: Math.round((last - first) / step) + 1 }, (_, i) => +(first + i * step).toPrecision(6));
  return (
    <figure>
      <div className="h-60" role="img" aria-label={`${series.name}: ${data.map((d) => `${d.value} on ${day(d.date)}`).join(", ")}`}>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            {range && <ReferenceArea y1={range[0]} y2={range[1]} fill="var(--color-ok)" fillOpacity={0.1} />}
            <XAxis dataKey="time" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(t) => new Date(t).toLocaleDateString(undefined, { month: "short", year: "2-digit" })} tick={{ fill: "var(--color-muted)", fontSize: 13 }} tickLine={false} axisLine={{ stroke: "var(--color-line)" }} minTickGap={40} padding={{ left: 14, right: 14 }} />
            <YAxis domain={[ticks[0], ticks[ticks.length - 1]]} ticks={ticks} width={46} tick={{ fill: "var(--color-muted)", fontSize: 13 }} tickLine={false} axisLine={false} />
            <Tooltip content={({ active, payload }) => {
              const p = active && payload?.[0]?.payload as (typeof data)[number] | undefined;
              return p ? <div className="rounded-xl bg-tip px-3 py-2 text-sm text-white shadow-xl"><b>{p.value} {series.unit}</b><br />{day(p.date)}<br />{p.source.label}<br />{p.verified ? "Verified" : "Not verified"}</div> : null;
            }} />
            <Line dataKey="value" stroke="var(--color-haem)" strokeWidth={2.5} animationDuration={600}
              dot={({ cx, cy, payload, index }) => <circle key={index} cx={cx} cy={cy} r={5} fill={payload.verified ? (payload.outside ? "var(--color-eosin)" : "var(--color-haem)") : "var(--color-surface)"} stroke={payload.outside ? "var(--color-eosin)" : "var(--color-haem)"} strokeWidth={2} strokeDasharray={payload.verified ? undefined : "2.5 2"} />} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-1 text-sm text-muted">{range ? `Shaded: range printed on the report, ${range[0]} to ${range[1]} ${series.unit}. ` : ""}Dashed points are not verified.</figcaption>
    </figure>
  );
}

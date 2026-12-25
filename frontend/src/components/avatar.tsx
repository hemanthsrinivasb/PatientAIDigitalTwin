"use client";
import clsx from "clsx";
import { useState } from "react";
import { personKey } from "@/lib/avatar/person";

const SIZES = { sm: "size-9 text-sm", md: "size-11 text-base", lg: "size-16 text-xl" };
const initials = (name: string) => name.replace(/^Dr\.?\s+/i, "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("") || "?";

/** A patient as the portrait of their figure (age and gender); staff as initials. Decorative: the name is always written next to it. */
export function Avatar({ name, patient, age, gender, size = "md", className }: {
  name: string; patient?: boolean; age?: number | null; gender?: string | null; size?: keyof typeof SIZES; className?: string;
}) {
  const [broken, setBroken] = useState(false), key = personKey(age, gender);
  const ring = "shrink-0 rounded-full ring-2 ring-surface";
  if (patient && !broken) return (
    // eslint-disable-next-line @next/next/no-img-element -- small static pictures, no optimisation needed
    <img src={`/avatars/portraits/${key}.webp`} alt="" aria-hidden width={64} height={64} loading="lazy" decoding="async" data-avatar={key}
      onError={() => setBroken(true)} className={clsx(ring, "bg-haem-soft object-cover", SIZES[size], className)} />
  );
  return <span aria-hidden data-avatar="initials" className={clsx(ring, "grid place-items-center bg-linear-to-br from-action to-deep font-display font-semibold text-white", SIZES[size], className)}>{initials(name)}</span>;
}

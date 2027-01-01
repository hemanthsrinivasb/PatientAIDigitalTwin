"use client";
import clsx from "clsx";
import type { Role } from "@/lib/avatar/scenes/parts";
import { RoleScene } from "./role-scene";
import { Words } from "./words";

/** The top of a staff home page: a greeting and the day's figures on a dark stage, with the role's animated person. */
export function StageHome({ role, title, lead, count, children }: { role: Role; title: string; lead?: string; count?: number; children?: React.ReactNode }) {
  return (
    <div data-theme="dark" className="stage relative mb-8 flex flex-col overflow-hidden rounded-panel lg:min-h-[35rem]">
      <div className="pointer-events-none relative z-10 flex grow flex-col justify-between gap-8 p-6 [&_a]:pointer-events-auto sm:p-9 lg:w-[54%]">
        <header><h1 className="text-[clamp(2.5rem,5vw,4.5rem)] leading-[0.98]"><Words>{title}</Words></h1>{lead && <p className="mt-4 max-w-[34ch] text-lg text-white/85">{lead}</p>}</header>
        {children}
      </div>
      <RoleScene role={role} count={count} className={clsx("h-[22rem] w-full data-[state=failed]:hidden sm:h-[26rem]", "[&_canvas]:[mask-image:linear-gradient(to_bottom,transparent,black_16%)] lg:[&_canvas]:[mask-image:linear-gradient(to_right,transparent_2%,black_34%)] lg:!absolute lg:inset-y-0 lg:right-0 lg:h-full lg:w-[56%]")} />
    </div>
  );
}

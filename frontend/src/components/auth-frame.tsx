"use client";
import Link from "next/link";
import { Human } from "./human";
import { Logo } from "./logo";

export function AuthFrame({ title, lead, children }: { title: string; lead?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh bg-surface lg:grid-cols-[minmax(0,1fr)_minmax(24rem,46vw)]">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Link href="/" className="w-fit"><Logo /></Link>
        <div className="mx-auto flex w-full max-w-lg grow flex-col justify-center py-10">
          <h1 className="text-[clamp(2.75rem,6vw,4.25rem)]">{title}</h1>{lead && <p className="mt-4 text-lg text-muted">{lead}</p>}
          <div className="mt-9">{children}</div>
        </div>
      </main>
      <aside aria-hidden inert className="hidden p-3 lg:block">
        <div className="stage sticky top-3 h-[calc(100dvh-1.5rem)] overflow-hidden rounded-panel"><Human dark bare age={30} gender="female" scan="follow" className="size-full" /></div>
      </aside>
    </div>
  );
}

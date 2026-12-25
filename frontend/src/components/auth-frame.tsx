"use client";
import Link from "next/link";
import { Figure } from "./figure";
import { Logo } from "./logo";

export function AuthFrame({ title, lead, children }: { title: string; lead?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_minmax(22rem,34rem)]">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Link href="/" className="w-fit"><Logo /></Link>
        <div className="mx-auto flex w-full max-w-lg grow flex-col justify-center py-10">
          <h1 className="text-4xl">{title}</h1>{lead && <p className="mt-2 text-muted">{lead}</p>}
          <div className="mt-8">{children}</div>
        </div>
      </main>
      <aside aria-hidden className="relative hidden overflow-hidden bg-deep lg:block">
        <div className="absolute inset-0 bg-[radial-gradient(80%_60%_at_50%_50%,#7a2d68_0%,transparent_75%)]" />
        <Figure dark className="sticky top-0 mx-auto h-dvh w-full" />
      </aside>
    </div>
  );
}

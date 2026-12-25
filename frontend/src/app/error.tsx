"use client";
import { Button } from "@/components/ui";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return <main className="mx-auto max-w-xl px-6 py-24"><h1 className="text-3xl">This page could not be shown</h1><p className="mb-6 mt-3 text-muted">Your data is safe. Load the page again, and if it keeps happening tell your administrator.</p><Button onClick={reset}>Load again</Button></main>;
}

import Link from "next/link";
export default function NotFound() {
  return <main className="mx-auto max-w-xl px-6 py-24"><h1 className="text-4xl">This page does not exist</h1><p className="mt-3 text-muted">The address may be wrong, or the page has moved.</p><Link href="/app" className="mt-6 inline-block font-semibold text-haem underline">Go to your dashboard</Link></main>;
}

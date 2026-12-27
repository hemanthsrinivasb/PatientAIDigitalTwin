import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/logo";

export const metadata: Metadata = { title: "Privacy notice" };

// Set when the website is built (scripts/live-start.ps1).
const contact = process.env.NEXT_PUBLIC_CONTACT;
const externalAi = process.env.NEXT_PUBLIC_EXTERNAL_AI !== "off";

// Each statement describes what the code does. Change both together.
const sections: [string, React.ReactNode[]][] = [
  ["What is stored", [
    "Your account details: name, email, password (only as a one-way hash) and, for patients, date of birth, gender and anything you add such as phone, blood group, allergies and history.",
    "The reports you upload, the text and values read from them, and your appointments, consultations, medicines, orders, symptom checks and questions to the assistant.",
    "When and from which internet address and browser you signed in, and a log of who opened or changed records.",
  ]],
  ["Where it is kept", [
    "On a computer run by the operator of this site, not in a commercial cloud database. The connection to it is encrypted, and uploaded files are stored encrypted.",
    "Text read from reports and the search index are not encrypted by the application. The operator, who controls that computer, is technically able to read what is stored on it.",
  ]],
  ["Who can see your records in the app", [
    "You.",
    "A doctor, only while you have given that doctor consent and you have an appointment with them or an accepted referral to them. You can withdraw consent at any time.",
    "Nurses and care coordinators on your care team, and caregivers you add, within what their role and your choices allow.",
    "A pharmacist sees your orders and what was prescribed for them, not your health record. Administrators manage accounts and read access logs; the app does not show them health records.",
  ]],
  ["What leaves this computer", [
    externalAi
      ? "An outside AI service is connected. Parts of your records are sent to it only if you allow this in your settings. Voice recordings may be sent to it to be turned into text."
      : "Your records are not sent to an outside AI service. Search and document reading run on the operator's computer.",
    "When you search for care nearby, your position (rounded to about 100 m) or the place you type is sent to OpenStreetMap, without your name. The map pictures are loaded from OpenStreetMap by your browser.",
    "If email is switched on, a short notice with a subject line and a sign-in link is sent through an email provider.",
  ]],
  ["Keeping and deleting", [
    "A document you delete disappears from the app at once. Its file and extracted text are erased after a retention period, seven years unless the operator has set another. Values already added to your health record stay there, and backups may hold copies.",
    "To ask for a copy, a correction or removal of your data, contact the operator.",
  ]],
];

export default function Page() {
  return (
    <main className="mx-auto max-w-2xl px-5 py-6 sm:py-10">
      <Link href="/" className="block w-fit"><Logo /></Link>
      <h1 className="mt-10 text-[clamp(2.5rem,6vw,3.75rem)]">Privacy notice</h1>
      <p className="mt-4 text-lg text-muted">What this service keeps about you, and who can see it.</p>
      {sections.map(([title, lines]) => (
        <section key={title} className="mt-10">
          <h2 className="text-2xl">{title}</h2>
          <ul className="mt-3 grid list-disc gap-2 pl-5">{lines.map((line, i) => <li key={i}>{line}</li>)}</ul>
        </section>
      ))}
      <section className="mt-10">
        <h2 className="text-2xl">Contact the operator</h2>
        <p className="mt-3">{contact ? <a className="font-semibold text-haem underline" href={`mailto:${contact}`}>{contact}</a> : "Ask the person or organisation who gave you this address."}</p>
      </section>
    </main>
  );
}

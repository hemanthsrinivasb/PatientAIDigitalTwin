"use client";
import { useGSAP } from "@gsap/react";
import clsx from "clsx";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { FileText, LockKeyhole, ScrollText, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { Figure, type Marker } from "@/components/figure";
import { Guide } from "@/components/guide";
import { Logo } from "@/components/logo";
import { useSession } from "@/lib/session";

gsap.registerPlugin(ScrollTrigger, useGSAP);

// One fictional person, year by year.
const YEARS: { year: number; note: string; markers: Marker[] }[] = [
  { year: 2021, note: "First visit. Migraine recorded.", markers: [
    { id: "head", site: "head", label: "Diagnosis", value: "Migraine", verified: true }] },
  { year: 2022, note: "A knee injury adds an X-ray report.", markers: [
    { id: "head", site: "head", label: "Diagnosis", value: "Migraine", verified: true },
    { id: "joints", site: "joints", label: "X-ray report", value: "Knee sprain", verified: true }] },
  { year: 2024, note: "Blood pressure starts to climb.", markers: [
    { id: "head", site: "head", label: "Diagnosis", value: "Migraine", verified: true },
    { id: "heart", site: "heart", label: "Blood pressure", value: "142/90 mmHg", tone: "alert", verified: true },
    { id: "joints", site: "joints", label: "X-ray report", value: "Knee sprain", verified: true }] },
  { year: 2025, note: "A lab report shows raised blood sugar.", markers: [
    { id: "head", site: "head", label: "Diagnosis", value: "Migraine", verified: true },
    { id: "heart", site: "heart", label: "Blood pressure", value: "138/88 mmHg", verified: true },
    { id: "blood", site: "blood", label: "HbA1c, above range", value: "7.9 %", tone: "alert", verified: true },
    { id: "kidney", site: "kidney", label: "Creatinine", value: "0.9 mg/dL", verified: true }] },
  { year: 2026, note: "Treatment is working. A new report waits for review.", markers: [
    { id: "head", site: "head", label: "Diagnosis", value: "Migraine", verified: true },
    { id: "heart", site: "heart", label: "Blood pressure", value: "128/82 mmHg", verified: true },
    { id: "blood", site: "blood", label: "HbA1c", value: "6.4 %", verified: true },
    { id: "kidney", site: "kidney", label: "Creatinine, not verified", value: "1.0 mg/dL", verified: false },
    { id: "lungs", site: "lungs", label: "Allergy on record", value: "Penicillin", tone: "alert", verified: true }] },
];

function Hero() {
  const root = useRef<HTMLElement>(null), progress = useRef(0);
  const [index, setIndex] = useState(3);
  const [selected, setSelected] = useState<string | null>("blood");
  const { state } = useSession();
  const now = YEARS[index];

  useGSAP(() => {
    const media = gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.timeline({ defaults: { ease: "power3.out" } })
        .to(progress, { current: 1, duration: 2.4, ease: "power2.inOut" })
        .from(".hero-line", { yPercent: 110, duration: 1, stagger: 0.12 }, 0.25)
        .from(".hero-rest", { opacity: 0, duration: 0.8, stagger: 0.12 }, 1.1);
    });
    media.add("(prefers-reduced-motion: reduce)", () => { progress.current = 1; });
  }, { scope: root });

  return (
    <section ref={root} className="relative overflow-hidden bg-deep text-white">
      <div aria-hidden className="absolute inset-0 bg-[radial-gradient(60%_75%_at_74%_55%,#8a2f68_0%,#4a2a78_38%,transparent_75%),radial-gradient(50%_60%_at_15%_100%,#2f2b80_0%,transparent_70%)]" />
      <div className="relative mx-auto grid min-h-[min(100dvh,58rem)] max-w-7xl grid-rows-[auto_1fr] px-5 sm:px-8">
        <header className="flex items-center justify-between py-5">
          <Logo />
          <nav className="flex items-center gap-2 sm:gap-6">
            <a href="#how" className="hidden hover:underline sm:block">How it works</a>
            <a href="#security" className="hidden hover:underline sm:block">Privacy</a>
            <Link href={state === "in" ? "/app" : "/login"} className="rounded-lg border border-white/40 px-4 py-2 font-semibold hover:bg-white hover:text-deep">{state === "in" ? "Open my record" : "Sign in"}</Link>
          </nav>
        </header>
        <div className="grid items-center gap-6 pb-10 lg:grid-cols-[1.05fr_1fr]">
          <div className="max-w-xl">
            <h1 className="text-[clamp(2.6rem,6.2vw,5rem)] font-semibold leading-[1.02] tracking-[-0.035em]">
              {["Years of records,", "one body,", "one picture."].map((line) => <span key={line} className="block overflow-hidden pb-[0.12em] -mb-[0.12em]"><span className="hero-line block">{line}</span></span>)}
            </h1>
            <p className="hero-rest mt-6 max-w-[46ch] text-lg text-white/85">Meridian reads your reports, prescriptions and visit notes, and places every result where it belongs. Your clinician confirms what matters.</p>
            <div className="hero-rest mt-8 flex flex-wrap gap-3">
              <Link href="/register" className="rounded-lg bg-white px-5 py-3 font-semibold text-deep hover:bg-[#fbe6ee]">Create your record</Link>
              <Link href="/login" className="rounded-lg border border-white/40 px-5 py-3 font-semibold hover:bg-white/10">Sign in as a clinician</Link>
            </div>
          </div>
          <div className="hero-rest">
            <Figure dark progress={progress} markers={now.markers} selected={selected} onSelect={(id) => setSelected(id === selected ? null : id)} className="h-[min(62dvh,38rem)] min-h-96 w-full" />
            <div className="mx-auto max-w-md">
              <label htmlFor="year" className="flex items-baseline justify-between"><span className="font-display text-3xl font-semibold tabular-nums">{now.year}</span><span className="text-right text-white/85">{now.note}</span></label>
              <input id="year" type="range" min={0} max={YEARS.length - 1} value={index} aria-valuetext={`${now.year}. ${now.note}`}
                onChange={(e) => { const next = +e.target.value; setIndex(next); setSelected(YEARS[next].markers.find((m) => m.tone === "alert")?.id ?? YEARS[next].markers.at(-1)!.id); }}
                className="mt-2 h-8 w-full accent-[#ff7fae]" />
              <p className="text-sm text-white/70">Drag through the years of a fictional patient.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

const STEPS = [
  { title: "You add a report", text: "A PDF, a photo or a scan. The file is encrypted and stays private to you and the people you choose." },
  { title: "Meridian reads it", text: "It picks out results, medicines and diagnoses, and keeps the exact line each came from. Anything it cannot quote is left out." },
  { title: "A clinician checks it", text: "Your doctor sees the value next to its source, then approves, corrects or rejects it." },
  { title: "It joins your picture", text: "Confirmed values become solid. They line up with earlier ones, so a change over time is easy to see." },
];
const TREND = [8.4, 7.9, 7.1, 6.4];

function Story() {
  const root = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  useGSAP(() => {
    const media = gsap.matchMedia();
    media.add("(min-width: 1024px) and (prefers-reduced-motion: no-preference)", () => {
      ScrollTrigger.create({ trigger: ".story-pin", start: "top 90px", end: "+=1900", pin: true, onUpdate: (self) => setStep(Math.min(3, Math.floor(self.progress * 4))) });
    });
  }, { scope: root });

  const points = TREND.map((v, i) => [30 + i * 95, 138 - (v - 5.4) * 34] as const);
  return (
    <section id="how" ref={root} className="mx-auto max-w-7xl px-5 py-20 sm:px-8 lg:py-28">
      <div className="story-pin">
        <h2 className="max-w-[20ch] text-4xl sm:text-5xl">How a line on paper becomes part of you</h2>
        <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_1.1fr]">
          <ol className="space-y-2">
            {STEPS.map((s, i) => (
              <li key={s.title}>
                <button onClick={() => setStep(i)} aria-pressed={step === i} className={clsx("grid w-full grid-cols-[2.5rem_1fr] rounded-lg px-3 py-3 text-left transition-colors", step === i ? "bg-surface" : "hover:bg-surface/60")}>
                  <span className={clsx("font-display text-2xl font-semibold", step >= i ? "text-haem" : "text-muted")}>{i + 1}</span>
                  <span><span className="block font-display text-xl font-semibold">{s.title}</span>
                    <span className={clsx("mt-1 block max-w-[52ch] text-muted", step !== i && "lg:hidden")}>{s.text}</span></span>
                </button>
              </li>
            ))}
          </ol>
          <div className="relative min-h-[26rem] rounded-2xl bg-surface p-6 sm:p-8" aria-live="polite">
            <div className="flex items-center gap-2 border-b border-line pb-4 text-muted"><FileText className="size-5" />Laboratory report, fictional sample</div>
            <div className="mt-5 space-y-3 text-lg">
              <p className="text-muted">Fasting glucose <span className="float-right">148 mg/dL</span></p>
              <p className={clsx("-mx-3 rounded-md px-3 py-1.5 transition-all duration-500", step === 0 ? "border-[1.5px] border-transparent" : step === 1 ? "unverified bg-eosin-soft" : "verified bg-haem-soft")}>HbA1c <span className="float-right font-semibold">7.9 %</span></p>
              <p className="text-muted">Creatinine <span className="float-right">0.9 mg/dL</span></p>
            </div>
            <div className="mt-8 min-h-44">
              {step === 0 && <p className="text-muted">Three lines of small print, filed away and easily forgotten.</p>}
              {step === 1 && <p><b>HbA1c, 7.9 %.</b> Read from line 2. Printed range 4.0 to 5.6. <span className="unverified ml-1 rounded px-2 py-0.5 text-sm">Not verified</span></p>}
              {step === 2 && <p className="flex items-center gap-2"><UserCheck className="size-5 text-haem" />Approved against the source line by the treating doctor.</p>}
              {step === 3 && (
                <figure>
                  <svg viewBox="0 0 345 165" className="w-full max-w-md" role="img" aria-label="HbA1c falling from 8.4 to 6.4 percent over four results">
                    <rect x="10" y="125" width="330" height="24" fill="var(--color-ok-soft)" /><text x="14" y="162" fontSize="11" fill="var(--color-ok)">Within the printed range</text>
                    <polyline points={points.map((p) => p.join(",")).join(" ")} fill="none" stroke="var(--color-haem)" strokeWidth="2.5" pathLength={1} strokeDasharray={1} strokeDashoffset={0}>
                      <animate attributeName="stroke-dashoffset" from="1" to="0" dur="1s" fill="freeze" />
                    </polyline>
                    {points.map(([x, y], i) => <g key={x}><circle cx={x} cy={y} r="5" fill={i < 3 ? "var(--color-eosin)" : "var(--color-haem)"} /><text x={x} y={y - 11} textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--color-ink)">{TREND[i]}</text></g>)}
                  </svg>
                  <figcaption className="text-muted">Four confirmed results, two years apart from first to last.</figcaption>
                </figure>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default function Landing() {
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-4 focus:py-2">Skip to content</a>
      <main id="main">
        <Hero />
        <Story />
        <section className="bg-surface">
          <div className="mx-auto max-w-7xl px-5 py-20 sm:px-8 lg:py-28">
            <h2 className="max-w-[22ch] text-4xl sm:text-5xl">One record, seen from where you stand</h2>
            <div className="mt-12 grid gap-x-12 gap-y-14 lg:grid-cols-[1.25fr_1fr]">
              <div className="lg:row-span-2">
                <h3 className="text-2xl">If it is your health</h3>
                <p className="mt-3 max-w-[56ch] text-lg text-muted">See your results over time, ask a question and get an answer that points to the document it came from. Decide which doctors, nurses and relatives may look, and take it back whenever you like.</p>
                <div className="mt-6 max-w-lg rounded-xl bg-glass p-5">
                  <p className="ml-auto w-fit rounded-lg bg-action px-4 py-2 text-white">When was my last tetanus shot?</p>
                  <p className="mt-3 w-fit max-w-[40ch] rounded-lg bg-surface px-4 py-2">Your records do not say. The copilot answers only from documents and visits it can cite.</p>
                </div>
              </div>
              <div>
                <h3 className="text-2xl">If you are treating someone</h3>
                <p className="mt-3 max-w-[50ch] text-muted">Open a briefing before the visit: allergies, current medicines, what changed since last time. Dictate the note, check it, sign it. A prescription is issued only when you approve it.</p>
              </div>
              <div>
                <h3 className="text-2xl">If you keep it all running</h3>
                <p className="mt-3 max-w-[50ch] text-muted">Verify doctors, set what each role may do, follow every access in the audit log. Administrators never see clinical content.</p>
              </div>
            </div>
          </div>
        </section>
        <section id="security" className="bg-deep text-white">
          <div className="mx-auto grid max-w-7xl gap-12 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:py-28">
            <h2 className="max-w-[16ch] text-4xl sm:text-5xl">Nobody looks without your say</h2>
            <dl className="space-y-8">
              {[[UserCheck, "Consent comes first", "A doctor needs both a care relationship and your consent. Withdraw it and the next request is refused."],
                [ScrollText, "Every look is written down", "Each time someone opens your record it is logged, and you can read that log yourself."],
                [LockKeyhole, "Files are encrypted", "Uploads are encrypted before they are stored and are never reachable by a public link."],
                [FileText, "AI only if you allow it", "Your records go to an external language model only after you switch that on. It is off to begin with."]].map(([Icon, title, text]) => {
                const I = Icon as typeof FileText;
                return <div key={title as string} className="grid grid-cols-[2.5rem_1fr]"><I className="mt-1 size-6 text-[#ff9cc0]" aria-hidden /><div><dt className="font-display text-xl font-semibold">{title as string}</dt><dd className="mt-1 max-w-[55ch] text-white/80">{text as string}</dd></div></div>;
              })}
            </dl>
          </div>
        </section>
        <section className="mx-auto flex max-w-7xl flex-wrap items-end justify-between gap-8 px-5 py-20 sm:px-8 lg:py-28">
          <h2 className="max-w-[18ch] text-4xl sm:text-5xl">Start with the last report you were handed</h2>
          <Link href="/register" className="rounded-lg bg-action px-6 py-3.5 text-lg font-semibold text-white hover:bg-deep">Create your record</Link>
        </section>
      </main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-7xl flex-wrap justify-between gap-8 px-5 py-10 sm:px-8">
          <div><Logo /><p className="mt-3 max-w-[48ch] text-muted">Meridian supports clinical decisions and does not make them. In an emergency, call your local emergency number.</p></div>
          <nav aria-label="Footer" className="flex gap-8 font-semibold"><Link href="/login" className="hover:underline">Sign in</Link><Link href="/register" className="hover:underline">Register</Link><a href="#security" className="hover:underline">Privacy</a></nav>
        </div>
      </footer>
      <Guide />
    </>
  );
}

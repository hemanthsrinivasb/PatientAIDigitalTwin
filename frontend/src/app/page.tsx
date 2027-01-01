"use client";
import { useGSAP } from "@gsap/react";
import clsx from "clsx";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { FileText, UserCheck } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useMemo, useRef, useState } from "react";
import type { Marker } from "@/components/figure";
import { Guide } from "@/components/guide";
import { Dust, PointerEffects } from "@/components/dust";
import { Human } from "@/components/human";
import { Logo } from "@/components/logo";
import { isStill } from "@/lib/motion";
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

const STEPS = [
  { title: "You add a report", text: "A PDF, a photo or a scan. The file is encrypted and stays private to you and the people you choose." },
  { title: "Meridian reads it", text: "It picks out results, medicines and diagnoses, and keeps the exact line each came from. Anything it cannot quote is left out." },
  { title: "A clinician checks it", text: "Your doctor sees the value next to its source, then approves, corrects or rejects it." },
  { title: "It joins your picture", text: "Confirmed values become solid. They line up with earlier ones, so a change over time is easy to see." },
];
// What the body shows at each step: nothing, a value nobody has checked, the checked value.
const LANDED: Marker[][] = [[], [], [], [{ id: "blood", site: "blood", label: "HbA1c", value: "7.9 %", verified: true, pulse: true }]];
const TREND = [8.4, 7.9, 7.1, 6.4], POINTS = TREND.map((v, i) => [30 + i * 95, 138 - (v - 5.4) * 34] as const);

/** The line of the report. It is one element that travels: read on the sheet, checked, then placed on the body. */
function Finding({ step }: { step: number }) {
  return (
    <motion.p layoutId="finding" transition={{ type: "spring", damping: 26, stiffness: 120 }} className={clsx("flex items-baseline justify-between gap-6 rounded-xl px-4 py-2.5 text-lg transition-[background-color,border-color,color] duration-500",
      step === 0 ? "border-[1.5px] border-transparent text-deep" : step === 1 ? "border-[1.5px] border-dashed border-[#d63f78] bg-[#fae3ec] text-deep" : "border-[1.5px] border-[#0f6b55] bg-fluor text-deep")}>
      <span>HbA1c</span><span className="font-semibold tabular-nums">7.9 %</span></motion.p>
  );
}
function Sheet({ step }: { step: number }) {
  return (
    <div className="w-full max-w-md">
      <motion.div animate={{ opacity: step === 3 ? 0.35 : 1, rotate: step === 0 ? -2.5 : 0 }} transition={{ type: "spring", damping: 22, stiffness: 140 }} className="rounded-[4px] bg-[#fbfaf6] p-5 text-deep shadow-[0_40px_90px_-30px_rgb(0_0_0/0.8)] sm:p-7">
        <p className="flex items-center gap-2 border-b border-deep/15 pb-3 text-[#5a5775]"><FileText className="size-5" aria-hidden />Laboratory report, fictional sample</p>
        <div className="mt-3 space-y-1 text-lg">
          <p className="flex justify-between px-4 py-1 text-[#5a5775]"><span>Fasting glucose</span><span>148 mg/dL</span></p>
          <div className="min-h-[3.1rem]">{step < 3 && <Finding step={step} />}</div>
          <p className="flex justify-between px-4 py-1 text-[#5a5775]"><span>Creatinine</span><span>0.9 mg/dL</span></p>
        </div>
      </motion.div>
      <div className="mt-5 min-h-24 text-white/85 lg:min-h-16">
        {step === 1 && <p><b className="text-white">HbA1c, 7.9 %.</b> Read from line 2. Printed range 4.0 to 5.6. Not verified yet.</p>}
        {step === 2 && <p className="flex items-center gap-2"><UserCheck className="size-5 shrink-0 text-fluor" aria-hidden />Approved against the source line by the treating doctor.</p>}
      </div>
    </div>
  );
}
function Trend() {
  return (
    <motion.figure initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.35, duration: 0.6 }} className="w-full max-w-sm">
      <svg viewBox="0 0 345 165" className="w-full" role="img" aria-label="HbA1c falling from 8.4 to 6.4 percent over four results">
        <rect x="10" y="125" width="330" height="24" fill="#52e6c4" opacity="0.16" /><text x="14" y="162" fontSize="11" fill="#52e6c4">Within the printed range</text>
        <polyline points={POINTS.map((p) => p.join(",")).join(" ")} fill="none" stroke="#ada6ff" strokeWidth="2.5" pathLength={1} strokeDasharray={1}><animate attributeName="stroke-dashoffset" from="1" to="0" begin="0s" dur="1.1s" fill="freeze" /></polyline>
        {POINTS.map(([x, y], i) => <g key={x}><circle cx={x} cy={y} r="5" fill={i < 3 ? "#ff5c9a" : "#52e6c4"} /><text x={x} y={y - 12} textAnchor="middle" fontSize="14" fontWeight="700" fill="white">{TREND[i]}</text></g>)}
      </svg>
      <figcaption className="text-white/75">Four confirmed results, two years apart from first to last.</figcaption>
    </motion.figure>
  );
}

/** The hero and the story share one body on one stage, so a line of a report can travel onto it. */
function Survey() {
  const root = useRef<HTMLDivElement>(null), { state } = useSession();
  const [index, setIndex] = useState(3), [selected, setSelected] = useState<string | null>("blood"), [step, setStep] = useState(-1);
  const now = YEARS[index], story = step >= 0;

  useGSAP(() => {
    const media = gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)", () => {
      if (isStill()) return;
      gsap.timeline({ defaults: { ease: "power4.out" } })
        .from(".hero-line", { yPercent: 108, duration: 1.3, stagger: 0.13 }, 0.1)
        .from(".hero-rest", { opacity: 0, y: 16, duration: 0.9, stagger: 0.1 }, 0.8);
    });
    gsap.utils.toArray<HTMLElement>(".story-step").forEach((el, i) => ScrollTrigger.create({ trigger: el, start: "top 62%", end: "bottom 62%", onEnter: () => setStep(i), onEnterBack: () => setStep(i), onLeaveBack: () => i === 0 && setStep(-1) }));
  }, { scope: root });

  // The same list object as long as nothing changed: a new one would redraw the still picture.
  const markers = useMemo(() => (story ? LANDED[step] : now.markers), [story, step, now]);
  return (
    <div ref={root} className="relative bg-deep text-white">
      <div className="stage pointer-events-none sticky top-0 z-0 h-dvh overflow-hidden text-[#ada6ff]"><Dust amount={90} />
        <svg aria-hidden viewBox="-500 -500 1000 1000" className="absolute left-1/2 top-[62%] size-[150vmin] -translate-x-1/2 -translate-y-1/2 opacity-25 lg:left-[73%] lg:top-1/2 lg:size-[118vmin]" fill="none" stroke="#8f82ff" strokeWidth="0.9">
          {[480, 443, 339, 184, 0].map((rx) => <ellipse key={rx} rx={rx} ry="480" />)}{[-0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75].map((h) => <ellipse key={h} cy={h * 480} rx={Math.sqrt(1 - h * h) * 480} ry={Math.sqrt(1 - h * h) * 60} />)}
        </svg>
        <div className={clsx("pointer-events-auto absolute inset-x-0 bottom-0 transition-[height,opacity] duration-700 lg:-right-[12%] lg:left-[34%] lg:h-[93%] lg:opacity-100", story ? "h-[46dvh] opacity-60 max-lg:bottom-auto max-lg:top-12 max-lg:[mask-image:linear-gradient(black_70%,transparent)]" : "h-[44dvh] max-lg:[@media(max-height:760px)]:opacity-45")}>
          <Human dark bare age={45} gender="female" scan={story ? (step === 3 ? "natural" : "survey") : "follow"} focus={story && step > 0 ? "blood" : null} markers={markers} selected={story ? null : selected} onSelect={(id) => setSelected(id === selected ? null : id)} className="size-full" />
        </div>
        <AnimatePresence>{step === 3 && <motion.div key="landed" exit={{ opacity: 0 }} className="absolute left-[calc(73%+2.5rem)] top-[53.5%] hidden w-56 -translate-y-1/2 lg:block"><Finding step={3} /></motion.div>}</AnimatePresence>
      </div>

      <div className="pointer-events-none relative z-10 -mt-[100dvh] [&_a]:pointer-events-auto [&_button]:pointer-events-auto [&_input]:pointer-events-auto">
        <section className="mx-auto flex min-h-dvh max-w-[100rem] flex-col px-5 sm:px-10">
          <header className="flex items-center justify-between py-5">
            <Logo />
            <nav className="flex items-center gap-2 sm:gap-7">
              <a href="#how" className="hidden hover:underline sm:block">How it works</a>
              <a href="#security" className="hidden hover:underline sm:block">Privacy</a>
              <Link href={state === "in" ? "/app" : "/login"} className="press rounded-full bg-white/10 px-5 py-2.5 font-semibold backdrop-blur-md hover:bg-white hover:text-deep">{state === "in" ? "Open my record" : "Sign in"}</Link>
            </nav>
          </header>
          <div className="flex grow flex-col justify-between gap-8 pb-6 pt-4 lg:pt-[2vh]">
            <div>
              <h1 className="wide text-[clamp(2.7rem,7.6vw,8.25rem)] leading-[0.93] lg:max-w-[9.5ch] lg:text-[min(7.4vw,11.6vh)]">
                {["Years of records,", "one body,", "one picture."].map((line) => <span key={line} className="-mb-[0.14em] block overflow-hidden pb-[0.14em]"><span className="hero-line block">{line} </span></span>)}
              </h1>
              <p className="hero-rest mt-5 max-w-[44ch] text-lg text-white/85 lg:mt-6">Meridian reads your reports, prescriptions and visit notes, and places every result where it belongs. Your clinician confirms what matters.</p>
              <div className="hero-rest mt-6 flex flex-wrap gap-2 sm:gap-3">
                <Link href="/register" className="press magnet rounded-full bg-white px-6 py-3.5 font-semibold text-deep hover:bg-fluor max-sm:px-3.5 max-sm:py-3 max-sm:text-[0.95rem]">Create your record</Link>
                <Link href="/login" className="press rounded-full bg-white/10 px-6 py-3.5 font-semibold backdrop-blur-md hover:bg-white/20 max-sm:px-3.5 max-sm:py-3 max-sm:text-[0.95rem]">Sign in as a clinician</Link>
              </div>
            </div>
            <div className="hero-rest max-lg:mt-[40dvh] max-lg:rounded-panel max-lg:bg-deep/85 max-lg:p-5 max-lg:ring-1 max-lg:ring-white/10 lg:max-w-[40%]">
              <label htmlFor="year" className="flex items-end gap-4"><span className="wide text-5xl leading-none tabular-nums lg:text-6xl">{now.year}</span><span className="max-w-[26ch] text-white/85">{now.note}</span></label>
              <input id="year" type="range" min={0} max={YEARS.length - 1} value={index} aria-valuetext={`${now.year}. ${now.note}`}
                onChange={(e) => { const next = +e.target.value; setIndex(next); setSelected(YEARS[next].markers.find((m) => m.tone === "alert")?.id ?? YEARS[next].markers.at(-1)!.id); }}
                className="years mt-3 w-full" />
              <div aria-hidden className="flex justify-between text-sm tabular-nums text-white/60">{YEARS.map((y, i) => <span key={y.year} className={clsx(i === index && "font-bold text-white")}>{y.year}</span>)}</div>
              <p className="mt-2 text-sm text-white/70">Drag through the years of a fictional patient.</p>
            </div>
          </div>
        </section>

        <section id="how" className="mx-auto max-w-[100rem] px-5 pb-[12vh] sm:px-10">
          <h2 className="wide max-w-[14ch] pt-[16vh] text-[clamp(2.4rem,5vw,5rem)] leading-[0.98]">How a line on paper becomes part of you</h2>
          <ol>
            {STEPS.map((s, i) => (
              <li key={s.title} className="story-step flex min-h-[92dvh] flex-col justify-end pb-[8vh] lg:justify-center lg:pb-0">
                <div className={clsx("max-w-xl transition-opacity duration-500 max-lg:rounded-panel max-lg:bg-deep/90 max-lg:p-5 max-lg:ring-1 max-lg:ring-white/10", story && step !== i && "lg:opacity-30")}>
                  <h3 className="text-3xl sm:text-4xl"><span className="mr-3 text-[#ada6ff] tabular-nums">{i + 1}</span>{s.title}</h3>
                  <p className="mt-3 max-w-[46ch] text-lg text-white/85">{s.text}</p>
                  <div className="mt-5 min-h-[17rem] lg:mt-7">{step === i && (i === 3 ? <Trend /> : <Sheet step={i} />)}</div>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}

const VIEWS = [
  ["If it is your health", "See your results over time, ask a question and get an answer that points to the document it came from. Decide which doctors, nurses and relatives may look, and take it back whenever you like."],
  ["If you are treating someone", "Open a briefing before the visit: allergies, current medicines, what changed since last time. Dictate the note, check it, sign it. A prescription is issued only when you approve it."],
  ["If you keep it all running", "Verify doctors, set what each role may do, follow every access in the audit log. Administrators never see clinical content."],
];
const PRIVACY = [
  ["Consent comes first", "A doctor needs both a care relationship and your consent. Withdraw it and the next request is refused."],
  ["Every look is written down", "Each time someone opens your record it is logged, and you can read that log yourself."],
  ["Files are encrypted", "Uploads are encrypted before they are stored and are never reachable by a public link."],
  ["AI only if you allow it", "Your records go to an external language model only after you switch that on. It is off to begin with."],
];

export default function Landing() {
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-4 focus:py-2">Skip to content</a>
      <main id="main">
        <Survey />
        <section className="mx-auto max-w-[100rem] px-5 py-24 sm:px-10 lg:py-40">
          <h2 className="wide max-w-[13ch] text-[clamp(2.4rem,6vw,6rem)] leading-[0.96]">One record, seen from where you stand</h2>
          <div className="mt-16 lg:mt-24">
            {VIEWS.map(([title, text], i) => (
              <div key={title} className="reveal-on-scroll grid gap-x-12 gap-y-4 border-t border-ink/20 py-9 lg:grid-cols-[1fr_1.25fr] lg:py-12">
                <h3 className="text-2xl sm:text-3xl">{title}</h3>
                <div><p className="max-w-[58ch] text-lg text-muted">{text}</p>
                  {i === 0 && <div className="mt-8 max-w-xl"><p className="ml-auto w-fit rounded-3xl rounded-br-md bg-action px-5 py-3 text-white">When was my last tetanus shot?</p><p className="mt-3 w-fit max-w-[44ch] rounded-3xl rounded-bl-md bg-surface px-5 py-3">Your records do not say. The copilot answers only from documents and visits it can cite.</p></div>}</div>
              </div>))}
          </div>
        </section>
        <section id="security" className="px-3">
          <div className="stage relative overflow-hidden rounded-panel px-5 py-20 sm:px-12 lg:rounded-[2.5rem] lg:py-32">
            <h2 className="grow-on-scroll wide max-w-[10ch] text-[clamp(2.8rem,9vw,9.5rem)] leading-[0.9]">Nobody looks without your say</h2>
            <dl className="mt-16 grid gap-x-12 gap-y-10 sm:grid-cols-2 lg:mt-28 lg:ml-auto lg:w-[68%]">
              {PRIVACY.map(([title, text]) => <div key={title} className="reveal-on-scroll"><dt className="font-display text-2xl font-semibold">{title}</dt><dd className="mt-2 max-w-[44ch] text-lg text-white/80">{text}</dd></div>)}
            </dl>
          </div>
        </section>
        <section className="mx-auto flex max-w-[100rem] flex-wrap items-end justify-between gap-10 px-5 py-24 sm:px-10 lg:py-40">
          <h2 className="wide max-w-[14ch] text-[clamp(2.4rem,6vw,6rem)] leading-[0.96]">Start with the last report you were handed</h2>
          <Link href="/register" className="press magnet rounded-full bg-action px-8 py-5 text-xl font-semibold text-white hover:bg-action-hover">Create your record</Link>
        </section>
      </main>
      <footer className="mx-auto max-w-[100rem] px-5 pb-24 sm:px-10">
        <div className="flex flex-wrap justify-between gap-8 border-t border-ink/20 pt-8">
          <div><Logo /><p className="mt-3 max-w-[48ch] text-muted">Meridian supports clinical decisions and does not make them. In an emergency, call your local emergency number.</p></div>
          <nav aria-label="Footer" className="flex gap-8 font-semibold"><Link href="/login" className="hover:underline">Sign in</Link><Link href="/register" className="hover:underline">Register</Link><a href="#security" className="hover:underline">Privacy</a></nav>
        </div>
      </footer>
      <Guide /><PointerEffects />
    </>
  );
}

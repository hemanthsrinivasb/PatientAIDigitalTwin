import type { Me } from "./types";

/** Everything the guide knows: each page and section, who has it, other words for it, and how it works. */
export interface Topic {
  title: string; how: string; words: string;
  /** Roles that have it; empty means everyone who is signed in. "OUT" is a visitor. */
  for: string; can?: string;
  path?: string; section?: string;
  /** Part of one patient's record, for people who look after patients. */
  tab?: string;
}
const CARE = "DOCTOR NURSE CARE_COORDINATOR CAREGIVER";
const TOPICS: Topic[] = [
  // Patients
  { for: "PATIENT", title: "Digital twin", path: "/app/twin", words: "body, figure, person, avatar, 3d, my health, overview, my twin", how: "The digital twin shows your results and diagnoses on a person of your age. Choose a point to read it. A dashed ring means no clinician has checked the value yet." },
  { for: "PATIENT", title: "Your years on the body", path: "/app/twin", section: "body-view", words: "slider, over time, year, years, replay, history, past, younger, time travel, evolution", how: "Under the person on the Digital twin page is a slider with the years of your record. Drag it or press play, and the body shows what was known in that year." },
  { for: "PATIENT", title: "Since your last visit", path: "/app/twin", section: "since-your-last-visit", words: "changes, changed, new, difference, what is new, news, latest changes, last visit", how: "This lists new results, medicines and resolved problems since your latest visit. Press \"Show on the body\" to see them on the person." },
  { for: "PATIENT", title: "Allergies", path: "/app/twin", section: "allergies", words: "allergy, allergic, penicillin", how: "Your allergies are on the Digital twin page. You can change the ones you entered under Settings, Profile." },
  { for: "PATIENT", title: "Results over time", path: "/app/twin", section: "results-over-time", words: "lab, labs, results, tests, chart, graph, trend, blood test, hba1c, sugar, cholesterol, vitals", how: "Each result has its own chart on the Digital twin page. The shaded band is the range printed on your report." },
  { for: "PATIENT", title: "Medicines in your record", path: "/app/twin", section: "medicines", words: "current medicines, medication, drugs, tablets, pills, what i take", how: "All medicines in your record, with where each one came from. To buy them, open Medicine orders." },
  { for: "PATIENT", title: "Diagnoses", path: "/app/twin", section: "diagnoses", words: "diagnosis, conditions, problems, disease, illness", how: "Your diagnoses and which visit or document each came from." },
  { for: "PATIENT", title: "What needs attention", path: "/app/twin", section: "what-needs-attention", words: "warnings, alerts, gaps, care gaps, important, urgent, to do", how: "These are reminders found by simple rules, such as a follow-up whose date has passed. Each says which record it comes from." },
  { for: "PATIENT", title: "Visits and follow-ups", path: "/app/twin", section: "follow-ups-and-care-plans", words: "follow up, followups, care plan, plan, next check", how: "Follow-ups and care plans from your doctors are on the Digital twin page." },
  { for: "PATIENT", title: "Timeline", path: "/app/timeline", words: "events, history, chronology, everything that happened, journal", how: "The timeline lists every event in your record, newest first. Use \"Show\" to see one kind only." },
  { for: "PATIENT", title: "Records", path: "/app/records", words: "documents, files, reports, upload, add document, pdf, scan, download file", how: "Open Records, choose the file and its type, and upload it. Meridian reads the values, and your doctor checks them before they count." },
  { for: "PATIENT", can: "copilot.use", title: "Copilot", path: "/app/copilot", words: "ask, question, ai, assistant, answer, summary, summarise", how: "Ask the copilot about what is in your record. Every answer names its source. For help with the website, ask me." },
  { for: "PATIENT", title: "Appointments", path: "/app/appointments", words: "visit, visits, booking, book, schedule, see a doctor, reschedule, move, cancel visit, waitlist", how: "Open Appointments and press \"Book an appointment\". Choose the specialty, doctor, day and time, and agree that the doctor may see your record. The doctor then confirms. You can move or cancel a visit in the same list." },
  { for: "PATIENT", can: "symptoms.analyze", title: "Find a specialist", path: "/app/symptoms", words: "symptoms, pain, hurts, hurt, where it hurts, mark, tap, which doctor, specialist, specialty, feeling ill, sick", how: "Tap the person where it hurts, say how bad it is, and add a few words if you like. Meridian suggests which kind of doctor fits. It does not diagnose. Your doctor sees the marks before your visit." },
  { for: "PATIENT", title: "Nearby doctors", path: "/app/nearby", words: "map, maps, google maps, near me, near, around, closest, clinic, hospital, location, directions, find a doctor", how: "Choose a specialty, then share your location or type a place. The map shows doctors, clinics and hospitals around it. You can only book the doctors listed as \"book here\"; call the others." },
  { for: "PATIENT", title: "Prescriptions", path: "/app/prescriptions", words: "prescription, prescribed", how: "Prescriptions your doctors issued here. From this page you can also order the medicines." },
  { for: "PATIENT", can: "medicines.order", title: "Medicine orders", path: "/app/medicines", words: "order, order medicine, buy, buy medicine, pharmacy, delivery, track, payment, pay, upi, qr, refill, cash", how: "Press \"Order medicines\", choose what you need and for how many days, and enter your address. Pay on delivery or choose the UPI code, which is a demo and takes no money. The page then follows the order to your door." },
  { for: "PATIENT", title: "Referrals", path: "/app/referrals", words: "referral, referred, second opinion", how: "Referrals from your doctors to specialists. The specialist sees your record only after you allow it here." },
  { for: "PATIENT", title: "Consent", path: "/app/consent", words: "privacy, access, share, sharing, permission, who can see, withdraw, revoke, allow", how: "Consent shows which doctors may see your record. Withdraw it at any time and the next request is refused." },
  { for: "PATIENT", title: "Family and care team", path: "/app/consent", section: "family-and-care-team", words: "caregiver, family, mother, father, brother, sister, spouse, nurse, relative, add someone", how: "Under Consent, add a family member by the email they registered with, and choose what they may do." },
  { for: "PATIENT", title: "Who opened your record", path: "/app/consent", section: "who-opened-your-record", words: "access log, opened, viewed, looked, audit, seen my record", how: "Every time someone opens your record it is listed under Consent." },
  { for: "PATIENT", title: "PDF summary", path: "/app/twin", words: "pdf, export, download, print, health summary", how: "On the Digital twin page, press \"PDF summary\" next to your name to download it." },
  // One patient's record
  { for: CARE, title: "Digital twin", path: "", tab: "twin", words: "body, figure, person, 3d, overview, twin", how: "The digital twin shows the patient's results and diagnoses on the body. Dashed means no clinician has checked the value." },
  { for: CARE, title: "Since the last visit", tab: "twin", path: "", section: "since-the-last-visit", words: "changes, changed, new, difference, last visit", how: "What reached the record since the latest finished visit. It is on the digital twin and at the top of the briefing." },
  { for: CARE, title: "Allergies", tab: "twin", path: "", section: "allergies", words: "allergy, allergic", how: "Allergies are on the patient's digital twin." },
  { for: CARE, title: "Results over time", tab: "twin", path: "", section: "results-over-time", words: "lab, labs, results, chart, trend, tests, vitals", how: "Every result as a chart, with the range printed on the report." },
  { for: CARE, title: "Medicines", tab: "twin", path: "", section: "medicines", words: "medication, drugs, current medicines", how: "All medicines in the patient's record with their source." },
  { for: "DOCTOR", can: "consultation.manage", title: "Briefing", tab: "brief", path: "", words: "brief, prepare, summary, before the visit, symptoms marked, where it hurts", how: "The briefing opens with what changed since the last visit and where the patient marked symptoms on the body. It also shows beside the visit form." },
  { for: CARE, title: "Timeline", tab: "timeline", path: "", words: "events, history", how: "Every event in the patient's record, newest first." },
  { for: CARE, title: "Records", tab: "records", path: "", words: "documents, files, reports, upload", how: "The patient's documents. Open one to compare each value with its line in the file." },
  { for: "DOCTOR NURSE", title: "Notes", tab: "notes", path: "", words: "note, dictate, dictation, voice, clinical note, soap", how: "Dictate or type, and Meridian arranges it into a draft. Nothing counts until a doctor signs it." },
  // People who look after patients
  { for: "DOCTOR NURSE CARE_COORDINATOR", title: "Patients", path: "/app/patients", words: "patient, patient list, people, find patient, search patient", how: "Everyone who gave you access. Search by name or record number. You can also ask me to open a patient by name." },
  { for: "DOCTOR", title: "Appointments", path: "/app/appointments", words: "visits, schedule, calendar, accept, start visit, hours, availability, day off, leave", how: "Accept or decline requests here, and press \"Start visit\" when the patient arrives. \"Set your hours\" decides what patients can book." },
  { for: "NURSE CARE_COORDINATOR CAREGIVER", title: "Appointments", path: "/app/appointments", words: "visits, schedule, calendar", how: "The appointments of the people you look after." },
  { for: "DOCTOR", can: "extraction.review", title: "Review values", path: "/app/review", words: "approve, extraction, check values, verify, unverified, dashed", how: "Values read from documents wait here. Compare each with its source line, then approve, correct or reject it." },
  { for: "DOCTOR NURSE", can: "prescription.draft", title: "Prescription drafts", path: "/app/prescriptions", words: "prescription, prescribe, draft, medicine", how: "Drafts wait here until a doctor approves them. Nothing is issued before that. To write one, open the patient and choose Prescriptions." },
  { for: "DOCTOR CARE_COORDINATOR CAREGIVER", title: "Referrals", path: "/app/referrals", words: "referral, refer, specialist", how: "Referrals you sent or received. To create one, open the patient and choose Referrals." },
  { for: "DOCTOR NURSE CARE_COORDINATOR", can: "followup.manage", title: "Follow-ups", path: "/app/followups", words: "follow up, followup, due, reminder", how: "Open follow-ups, soonest first. Schedule one from the patient's page." },
  { for: "CAREGIVER", title: "People I care for", path: "/app", words: "family, patients, patient, people", how: "People who gave you access. If the list is empty, ask them to add your email under Consent." },
  { for: "PHARMACIST", title: "Medicine orders", path: "/app", words: "orders, order, delivery, pack, accept, payment, queue", how: "Accept an order with its price or decline it with a reason, then move it through packed, sent out and delivered. Record the payment when you have it." },
  // Administrators
  { for: "ADMIN", title: "Users", path: "/app/admin/users", words: "accounts, user, add doctor, register doctor, new doctor, nurse, pharmacist, staff, deactivate, licence, license, verify doctor", how: "Press \"Add staff account\" to create doctors, nurses, coordinators, pharmacists and administrators. A doctor needs a licence number, which you then verify in the same list." },
  { for: "ADMIN", title: "Roles", path: "/app/admin/roles", words: "permissions, rights, role", how: "Switch a permission on or off for everyone with a role." },
  { for: "ADMIN", title: "Audit log", path: "/app/admin/audit", words: "audit, log, who did, access, history", how: "Every access and change, newest first. Entries cannot be changed." },
  { for: "ADMIN", title: "Consent", path: "/app/admin/consents", words: "consents, access granted", how: "How many consents are active or withdrawn, without clinical content." },
  { for: "ADMIN", title: "Monitoring", path: "/app/admin/monitoring", words: "jobs, errors, failed, system", how: "Background work, errors and email delivery." },
  { for: "ADMIN", title: "System health", path: "/app", section: "system-health", words: "health, status, database, working, server", how: "The state of each part of the platform is on the overview." },
  { for: "ADMIN", title: "Labs and specialties", path: "/app/admin/directory", words: "laboratory, laboratories, lab, specialty, specialties, directory", how: "Add laboratories and medical specialties here." },
  // Everyone
  { for: "", title: "Home", path: "/app", words: "dashboard, start, overview, main page, home page, today", how: "Your home page shows what matters now." },
  { for: "", title: "Notifications", path: "/app/notifications", words: "messages, bell, unread, alerts", how: "The bell at the top shows new messages." },
  { for: "", title: "Settings", path: "/app/settings", words: "account, preferences", how: "Your profile, password, two-step sign-in and the look of the app." },
  { for: "", title: "Profile", path: "/app/settings", section: "profile", words: "name, phone, date of birth, blood group, edit my details, emergency contact", how: "Change your details under Settings, Profile." },
  { for: "", title: "Password", path: "/app/settings", section: "password", words: "change password, forgot password", how: "Change it under Settings, Password. If you forgot it, an administrator has to help: there is no reset by email yet." },
  { for: "", title: "Two-step sign-in", path: "/app/settings", section: "two-step-sign-in", words: "2fa, mfa, two factor, authenticator, security code", how: "Turn it on under Settings. You scan a code with an authenticator app and enter its number when you sign in." },
  { for: "", title: "Appearance", path: "/app/settings", section: "appearance", words: "theme, dark, light, colour, color, dark mode, light mode", how: "Say \"dark mode\" or \"light mode\" and I switch it. The choice is also under Settings, Appearance." },
  { for: "", title: "Signed-in devices", path: "/app/settings", section: "signed-in-devices", words: "devices, sessions, sign out everywhere", how: "See where you are signed in, and end any session." },
  // Visitors
  { for: "OUT", title: "Sign in", path: "/login", words: "login, log in, my account, enter", how: "Sign in with your email and password." },
  { for: "OUT", title: "Create an account", path: "/register", words: "register, sign up, signup, join, new patient, caregiver", how: "Patients and caregivers can create an account themselves. Doctors get theirs from the administrator." },
  { for: "OUT", title: "Accounts for doctors", path: "/login", words: "doctor, clinician, physician, join as a doctor, nurse", how: "Doctors do not sign up here. The administrator creates the account and verifies the licence. Then sign in with your email." },
  { for: "OUT", title: "How it works", path: "/", section: "how", words: "what is this, what is meridian, about, explain, platform, digital twin", how: "Meridian reads your medical documents and shows the results on one picture of you. A clinician confirms each value, and every value keeps its source." },
  { for: "OUT", title: "Privacy", path: "/", section: "security", words: "security, safe, data, consent, private", how: "A doctor sees your record only while you agree. Every access is logged, and you can read that list." },
];

const STOP = new Set("a an the my me i to of on in at for is are do does can could would you your please and or it this that with page section screen part tab go open show take bring navigate get move jump see view find want need where what how when who let us there from be will just directly into up now use using work works".split(" "));
const stem = (w: string) => (w.length > 4 ? w.replace(/(ies)$/, "y").replace(/(ing|ed|es|s)$/, "") : w.length > 3 ? w.replace(/s$/, "") : w);
const plain = (t: string) => t.toLowerCase().replace(/['’]/g, "").replace(/[^\p{L}\d]+/gu, " ").trim();
const tokens = (t: string) => plain(t).split(" ").filter((w) => w && !STOP.has(w)).map(stem);
const alike = (a: string, b: string) => a === b || (Math.min(a.length, b.length) >= 4 && (a.startsWith(b) || b.startsWith(a)));

export function topicsFor(me: Me | null): Topic[] {
  return TOPICS.filter((t) => (me ? (t.for ? t.for.split(" ").includes(me.role) : true) && (!t.can || me.permissions.includes(t.can)) : t.for === "OUT"));
}
export function search(text: string, topics: Topic[]) {
  const asked = plain(text), wanted = tokens(text);
  if (!wanted.length && asked.split(" ").length > 3) return [];
  return topics.map((topic) => {
    const title = tokens(topic.title), phrases = topic.words.split(",").map(plain), other = tokens(topic.words);
    let score = 0;
    for (const w of wanted) score += title.some((t) => alike(t, w)) ? 3 : other.some((t) => alike(t, w)) ? 2 : 0;
    if (` ${asked} `.includes(` ${plain(topic.title)} `)) score += 4;
    for (const p of phrases) if (p.includes(" ") && ` ${asked} `.includes(` ${p} `)) score += 3;
    // A title fully named beats one that only shares a word.
    if (title.length && title.every((t) => wanted.some((w) => alike(t, w)))) score += 1;
    return { topic, score: score / Math.max(1, wanted.length) ** 0.5 };
  }).filter((r) => r.score >= 1.4).sort((a, b) => b.score - a.score || Number(!!b.topic.section) - Number(!!a.topic.section)); // "password settings": the section is the closer match
}

const EMERGENCY = /chest (?:pain|pressure|tightness)|(?:can'?t|cannot|can not|trouble|difficulty) breath|slurred speech|face (?:is )?droop|unconscious|seizure|(?:heavy|severe) bleeding|suicid|kill myself|end my life|hurt myself|self.?harm|overdose/i;
const GO = /\b(?:go|open|show|take|bring|navigate|jump|visit|switch|see|view|where)\b/i;
const OWN = /^(?:what|when|why|which|is|are|was|were|did|do|am|should|has|have|how (?:is|are|was|were|has|have|high|low|much|did))\b.*\b(?:my|i|me)\b/i;

export type Reply =
  | { kind: "emergency" } | { kind: "help" } | { kind: "theme"; dark: boolean } | { kind: "copilot" } | { kind: "none" }
  | { kind: "go"; topic: Topic; others: Topic[] } | { kind: "answer"; topic: Topic; others: Topic[] };

/** Decides what a message means. Everything happens in the browser: no model, and nothing is sent. */
export function understand(text: string, me: Me | null): Reply {
  const t = plain(text);
  if (EMERGENCY.test(text)) return { kind: "emergency" };
  if (/^(?:hi|hello|hey|help|help me|namaste|good (?:morning|afternoon|evening))$/.test(t) || /what (?:can|do) you do|how do you work|who are you/.test(t)) return { kind: "help" };
  const mode = /\b(dark|light)\b(?: mode| theme)?$/.exec(t);
  if (mode && !/^(?:how|what|where)/.test(t)) return { kind: "theme", dark: mode[1] === "dark" };
  const found = search(text, topicsFor(me)), best = found[0]?.topic, others = found.slice(1, 4).map((r) => r.topic);
  const how = /^(?:how|what|can i|why|who|explain|tell me|when)\b/.test(t) || /\bhow (?:do|to|can)\b/.test(t);
  // "What was my last HbA1c?" is about the record; "How do I book?" is about the website.
  const health = !!me?.patient_id && me.permissions.includes("copilot.use") && OWN.test(t) && !/^(?:what|how) (?:do|can|should) i (?:do|use|book|order|add|change|upload|find|see|get|pay|cancel|mark)\b/.test(t) && !/^(?:can|where)/.test(t);
  if (health && !/\b(?:page|section|screen|website|app)\b/.test(t)) return { kind: "copilot" };
  if (!best) return { kind: "none" };
  if (how && !/^(?:show|take|open|go)\b/.test(t)) return { kind: "answer", topic: best, others };
  if (GO.test(text) || t.split(" ").length <= 4) return { kind: "go", topic: best, others };
  return { kind: "answer", topic: best, others };
}

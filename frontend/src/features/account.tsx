"use client";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { Badge, Button, Empty, Field, Input, Load, Modal, Notice, PageHead, Pager, Section, Select, Switch, Textarea, toneOf } from "@/components/ui";
import { MotionChoices, ThemeChoices } from "@/components/theme-switch";
import { api } from "@/lib/api";
import { day, isoDay, moment, words } from "@/lib/format";
import { useAction, useGet, useMe, useSession } from "@/lib/session";
import type { Paged } from "@/lib/types";

interface Consents {
  doctors: { consent_id: number; provider_id: number; doctor: string; specialty: string; status: string; granted_on: string; effective_until: string | null }[];
  requested: { provider_id: number; doctor: string; specialty: string }[]; allow_external_ai: boolean; ai_configured: boolean;
  people: { link_id: number; kind: string; role: string; name: string; relationship: string | null; scopes: string[]; status: string; asked_by_you: boolean }[];
}
const SCOPES = { VIEW: "See the record", UPLOAD: "Add documents", COPILOT: "Ask the copilot" };
const ACTIONS: Record<string, string> = { VIEW_TWIN: "Opened the digital twin", VIEW_TIMELINE: "Opened the timeline", VIEW_DOCUMENTS: "Listed documents", VIEW_DOCUMENT: "Opened a document", DOWNLOAD_DOCUMENT: "Downloaded a document", VIEW_BRIEF: "Read the visit briefing", ASK_ASSISTANT: "Asked the copilot", ACCESS_DENIED: "Was refused access", VIEW_EXTRACTIONS: "Reviewed document values", CONSENT_CHANGE: "Changed consent" };

export function Consent() {
  const query = useGet<Consents>("/consents"), [adding, setAdding] = useState(false), [offset, setOffset] = useState(0);
  const log = useGet<Paged<{ at: string; who: string; role: string; action: string }>>(`/access-log?limit=12&offset=${offset}`);
  const post = useAction(({ path, body }: { path: string; body?: unknown }) => api(path, "POST", body), "Consent updated");
  const prefer = useAction((on: boolean) => api("/consents/preferences", "PUT", { allow_external_ai: on }), "Preference saved");
  const invite = useAction((f: FormData) => api("/consents/caregivers", "POST", { email: f.get("email"), relationship: f.get("relationship"), scopes: ["VIEW", ...f.getAll("scope")], confirm: true }), "Access given");
  return <>
    <PageHead title="Consent" lead="You decide who may see your record. A change takes effect on their next click." />
    <Load query={query}>{(c) => <div className="space-y-5">
      {(c.requested.length > 0 || c.people.some((p) => p.status === "PENDING")) && <Section title="Waiting for your answer"><ul className="divide-y divide-line">
        {c.requested.map((r) => <li key={r.provider_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0"><span><b>{r.doctor}</b>, {words(r.specialty).toLowerCase()}, received a referral for you</span><Button small onClick={() => post.mutate({ path: "/consents", body: { provider_id: r.provider_id, days: 90 } })}>Allow for 90 days</Button></li>)}
        {c.people.filter((p) => p.status === "PENDING").map((p) => <li key={p.link_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0"><span><b>{p.name}</b>, {words(p.role).toLowerCase()}, would join your care team</span><span className="flex gap-2"><Button small onClick={() => post.mutate({ path: `/consents/people/${p.link_id}/decision`, body: { accept: true } })}>Allow</Button><Button small variant="danger" onClick={() => post.mutate({ path: `/consents/people/${p.link_id}/decision`, body: { accept: false } })}>Decline</Button></span></li>)}</ul></Section>}
      <Section title="Doctors">{c.doctors.length ? <ul className="divide-y divide-line">{c.doctors.map((d) => <li key={d.consent_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0"><span><b>{d.doctor}</b>, {words(d.specialty).toLowerCase()}<br /><span className="text-sm text-muted">Since {day(d.granted_on)}{d.effective_until && `, until ${day(d.effective_until)}`}</span></span><span className="flex items-center gap-3"><Badge tone={toneOf(d.status)}>{d.status === "GRANTED" ? "Has access" : d.status === "REVOKED" ? "Withdrawn" : "Ended"}</Badge>{d.status === "GRANTED" ? <Button small variant="danger" onClick={() => post.mutate({ path: `/consents/${d.consent_id}/revoke` })}>Withdraw access</Button> : <Button small variant="quiet" onClick={() => post.mutate({ path: "/consents", body: { provider_id: d.provider_id } })}>Allow again</Button>}</span></li>)}</ul> : <Empty>No doctor has access. Booking an appointment gives that doctor access.</Empty>}</Section>
      <Section title="Family and care team" action={<Button small onClick={() => setAdding(true)}>Add a caregiver</Button>}>{c.people.some((p) => p.status !== "PENDING") ? <ul className="divide-y divide-line">{c.people.filter((p) => p.status !== "PENDING").map((p) => <li key={p.link_id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0"><span><b>{p.name}</b>, {p.relationship?.toLowerCase() ?? words(p.role).toLowerCase()}<br /><span className="text-sm text-muted">{p.scopes.map((s) => SCOPES[s as keyof typeof SCOPES]).join(", ")}</span></span><span className="flex items-center gap-3"><Badge tone={toneOf(p.status)}>{p.status === "ACTIVE" ? "Has access" : words(p.status)}</Badge>{p.status === "ACTIVE" && <Button small variant="danger" onClick={() => post.mutate({ path: `/consents/people/${p.link_id}/revoke` })}>Withdraw access</Button>}</span></li>)}</ul> : <Empty>Nobody else has access.</Empty>}</Section>
      <Section><div className="flex items-start justify-between gap-6"><div><h2 className="text-lg">Use an external language model</h2><p className="mt-1 max-w-[62ch] text-muted">When this is on, your questions and the matching parts of your record are sent to the language model this service is set up with, to write answers and read documents. When it is off, nothing leaves this system.</p>{!c.ai_configured && <p className="mt-2 text-sm text-muted">No language model is set up at the moment.</p>}</div><Switch label="Use an external language model" checked={c.allow_external_ai} disabled={prefer.isPending} onCheckedChange={(on) => prefer.mutate(on)} /></div></Section>
      <Section title="Who opened your record"><Load query={log}>{(p) => <><ul className="divide-y divide-line">{p.items.map((e, i) => <li key={i} className="flex flex-wrap justify-between gap-2 py-2.5"><span><b>{e.who}</b> {(ACTIONS[e.action] ?? words(e.action)).replace(/^./, (x) => x.toLowerCase())}</span><span className="text-sm text-muted">{moment(e.at)}</span></li>)}</ul><Pager page={p} onChange={setOffset} /></>}</Load></Section>
    </div>}</Load>
    <Modal open={adding} onClose={() => setAdding(false)} title="Add a caregiver" description="They need a caregiver account first. Use the email they registered with."><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); invite.mutate(new FormData(e.currentTarget), { onSuccess: () => setAdding(false) }); }}>
      <Field label="Their email"><Input type="email" name="email" required /></Field><Field label="Relationship"><Input name="relationship" placeholder="Daughter, partner, legal guardian" required /></Field>
      <fieldset><legend className="mb-1 font-semibold">They may also</legend>{(["UPLOAD", "COPILOT"] as const).map((s) => <label key={s} className="flex items-center gap-2 py-1"><input type="checkbox" name="scope" value={s} className="size-5 accent-haem" />{SCOPES[s]}</label>)}</fieldset>
      <label className="flex gap-3 rounded-lg bg-glass p-3"><input type="checkbox" required className="mt-1 size-5 accent-haem" /><span>I choose freely to let this person see my health record.</span></label><Button type="submit" busy={invite.isPending}>Give access</Button></form></Modal>
  </>;
}

type Notice_ = { id: number; title: string; message: string; status: string; created_at: string };
/** The messages are shown in full, so seeing them is reading them: after a moment the page on screen is marked as read. */
const READING_MS = 1500;
export function Notifications() {
  const [offset, setOffset] = useState(0), query = useGet<Paged<Notice_> & { unread: number }>(`/notifications?limit=20&offset=${offset}`);
  const read = useAction((ids: number[] | null) => api("/notifications/read", "POST", { ids }));
  const mark = read.mutate, fresh = (query.data?.items ?? []).filter((n) => n.status === "UNREAD").map((n) => n.id).join();
  useEffect(() => {
    if (!fresh) return;
    const timer = setTimeout(() => mark(fresh.split(",").map(Number)), READING_MS);
    return () => clearTimeout(timer);
  }, [fresh, mark]);
  return <><PageHead title="Notifications">{(query.data?.unread ?? 0) > (fresh ? fresh.split(",").length : 0) && <Button variant="quiet" busy={read.isPending} onClick={() => read.mutate(null)}>Mark all as read</Button>}</PageHead>
    <Section><Load query={query}>{(p) => p.items.length ? <><ul className="divide-y divide-line">{p.items.map((n) => <li key={n.id} className="flex gap-3 py-3 first:pt-0"><span aria-hidden className={`mt-2 size-2.5 shrink-0 rounded-full bg-signal transition-opacity duration-700 ${n.status === "UNREAD" ? "" : "opacity-0"}`} /><div className="grow"><p className="font-semibold">{n.title}{n.status === "UNREAD" && <span className="sr-only"> (unread)</span>}</p><p>{n.message}</p><p className="text-sm text-muted">{moment(n.created_at)}</p></div></li>)}</ul><Pager page={p} onChange={setOffset} /></> : <Empty>Nothing yet. News about appointments, documents and referrals arrives here.</Empty>}</Load></Section></>;
}

function ProfileForm() {
  const me = useMe(), { reload } = useSession(), query = useGet<Record<string, string | number | boolean | null>>("/users/me/profile");
  const save = useAction(async (f: FormData) => { const body: Record<string, unknown> = Object.fromEntries([...f].map(([k, v]) => [k, v === "" ? null : v])); if (me.role === "PATIENT") body.email_notifications = f.has("email_notifications"); if (body.years_of_experience) body.years_of_experience = +(body.years_of_experience as string); await api("/users/me/profile", "PATCH", body); await reload(); }, "Profile saved");
  return <Load query={query}>{(p) => { const text = (n: string, l: string, t = "text") => <Field key={n} label={l}><Input name={n} type={t} defaultValue={String(p[n] ?? "")} max={t === "date" ? isoDay() : undefined} /></Field>; return (
    <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate(new FormData(e.currentTarget)); }}>
      {me.role === "DOCTOR" ? <p className="text-muted sm:col-span-2">Your name, specialty and licence number can be changed only by an administrator.</p> : <>{text("first_name", "First name")}{text("last_name", "Last name")}</>}{text("phone", "Phone", "tel")}{me.role === "DOCTOR" && text("years_of_experience", "Years of experience", "number")}
      {me.role === "PATIENT" && <>{text("date_of_birth", "Date of birth", "date")}<Field label="Gender"><Select name="gender" defaultValue={String(p.gender ?? "")}><option value="">Not stated</option>{["FEMALE", "MALE", "OTHER"].map((g) => <option key={g} value={g}>{words(g)}</option>)}</Select></Field><Field label="Blood group"><Select name="blood_group" defaultValue={String(p.blood_group ?? "")}><option value="">Unknown</option>{["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((g) => <option key={g}>{g}</option>)}</Select></Field>
        {text("emergency_contact_name", "Emergency contact")}{text("emergency_contact_phone", "Emergency contact phone", "tel")}<Field label="Allergies" hint="Separate with commas." className="sm:col-span-2"><Input name="allergies" defaultValue={String(p.allergies_text ?? "")} /></Field><Field label="Medical history" className="sm:col-span-2"><Textarea name="medical_history" defaultValue={String(p.medical_history ?? "")} /></Field>
        <label className="flex items-center gap-3 sm:col-span-2"><input type="checkbox" name="email_notifications" defaultChecked={!!p.email_notifications} className="size-5 accent-haem" />Email me when something changes. Emails never contain health details.</label></>}
      <Button type="submit" busy={save.isPending} className="w-fit">Save profile</Button></form>); }}</Load>;
}
function Mfa() {
  const me = useMe(), { reload } = useSession(), [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null), [value, setValue] = useState("");
  const begin = useAction(() => api<{ secret: string; uri: string }>("/auth/mfa/setup", "POST"));
  const done = useAction(async () => { await api(me.mfa_enabled ? "/auth/mfa/disable" : "/auth/mfa/enable", "POST", me.mfa_enabled ? { password: value } : { code: value }); await reload(); }, me.mfa_enabled ? "Two-step sign-in is off" : "Two-step sign-in is on");
  const form = (label: string, button: string) => <form className="mt-4 flex max-w-sm items-end gap-2" onSubmit={(e) => { e.preventDefault(); done.mutate(undefined, { onSuccess: () => { setSetup(null); setValue(""); } }); }}><Field label={label} className="grow"><Input required type={me.mfa_enabled ? "password" : "text"} autoComplete={me.mfa_enabled ? "current-password" : "one-time-code"} value={value} onChange={(e) => setValue(e.target.value)} /></Field><Button type="submit" variant={me.mfa_enabled ? "danger" : "primary"} busy={done.isPending}>{button}</Button></form>;
  if (me.mfa_enabled) return <><p className="text-muted">On. You enter a code from your authenticator app when you sign in.</p>{form("Password", "Turn off")}</>;
  return <><p className="text-muted">Ask for a code from an authenticator app at each sign-in, so a stolen password is not enough.</p>{setup ? <><div className="mt-4 flex flex-wrap items-center gap-5"><div className="rounded-lg border border-line p-3"><QRCodeSVG value={setup.uri} size={148} title="QR code for your authenticator app" /></div><p className="max-w-xs">Scan this with your app, or type the key<br /><code className="break-all font-semibold">{setup.secret}</code></p></div>{form("Code from the app", "Turn on")}</> : <Button className="mt-4" busy={begin.isPending} onClick={() => begin.mutate(undefined, { onSuccess: setSetup })}>Set up two-step sign-in</Button>}</>;
}
export function SettingsView() {
  const [error, setError] = useState(""), sessions = useGet<{ session_id: number; current: boolean; device: string; ip_address: string; last_used_at: string }[]>("/auth/sessions");
  const password = useAction((f: FormData) => api("/auth/password", "POST", { current_password: f.get("current"), new_password: f.get("new") }), "Password changed. Other devices are signed out.");
  const end = useAction((id: number) => api(`/auth/sessions/${id}`, "DELETE"), "Device signed out");
  const device = (ua: string) => `${/Edg/.test(ua) ? "Edge" : /Chrome/.test(ua) ? "Chrome" : /Firefox/.test(ua) ? "Firefox" : /Safari/.test(ua) ? "Safari" : "A browser"} on ${/Windows/.test(ua) ? "Windows" : /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Mac/.test(ua) ? "Mac" : "another device"}`;
  return <><PageHead title="Settings" /><div className="space-y-5"><Section title="Profile"><ProfileForm /></Section>
    <Section title="Appearance"><p className="-mt-2 mb-4 text-muted">Saved in this browser. &ldquo;Same as this device&rdquo; follows the light or dark setting of your system.</p><ThemeChoices /><h3 className="mb-2 mt-7 text-lg">Motion</h3><p className="mb-4 text-muted">&ldquo;Calm&rdquo; keeps the people, particles and panels still. If your device asks for less motion, everything is calm already.</p><MotionChoices /></Section>
    <Section title="Password"><form className="grid max-w-xl gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); const target = e.currentTarget, f = new FormData(target); if (f.get("new") !== f.get("again")) return setError("The two passwords differ."); setError(""); password.mutate(f, { onSuccess: () => target.reset() }); }}><Field label="Current password" className="sm:col-span-2"><Input type="password" name="current" required autoComplete="current-password" /></Field><Field label="New password" hint="10 or more characters, with upper case, lower case and a number."><Input type="password" name="new" required minLength={10} autoComplete="new-password" /></Field><Field label="Repeat new password" error={error}><Input type="password" name="again" required autoComplete="new-password" /></Field><Button type="submit" busy={password.isPending} className="w-fit">Change password</Button></form></Section>
    <Section title="Two-step sign-in"><Mfa /></Section>
    <Section title="Signed-in devices"><Load query={sessions}>{(l) => <ul className="divide-y divide-line">{l.map((s) => <li key={s.session_id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0"><span><b>{device(s.device ?? "")}</b>{s.current && " (this one)"}<br /><span className="text-sm text-muted">{s.ip_address}, last used {moment(s.last_used_at)}</span></span>{!s.current && <Button small variant="danger" onClick={() => end.mutate(s.session_id)}>Sign out</Button>}</li>)}</ul>}</Load></Section>
    <Notice tone="plain">Meridian supports care and does not replace it. In an emergency, call your local emergency number.</Notice></div></>;
}

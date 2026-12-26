"use client";
import clsx from "clsx";
import { Activity, Bell, Bot, CalendarDays, ChevronsLeft, ClipboardCheck, ClipboardList, Ellipsis, FileText, FlaskConical, LayoutDashboard, LogOut, MapPin, Package, PersonStanding, Pill, ScrollText, Settings, ShieldCheck, Share2, SlidersHorizontal, Stethoscope, Users, X, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { Avatar } from "./avatar";
import { Field } from "./field";
import { Guide } from "./guide";
import { Logo } from "./logo";
import { ThemeSwitch } from "./theme-switch";
import { Button, Loading, Notice } from "./ui";
import { ageFrom } from "@/lib/avatar/person";
import { words } from "@/lib/format";
import { useCan, useGet, useSession } from "@/lib/session";
import type { Me } from "@/lib/types";

type Link_ = [href: string, label: string, icon: LucideIcon, permission?: string];
const NAV: Record<string, Link_[]> = {
  PATIENT: [
    ["/app", "Home", LayoutDashboard], ["/app/twin", "Digital twin", PersonStanding], ["/app/timeline", "Timeline", Activity], ["/app/records", "Records", FileText],
    ["/app/copilot", "Copilot", Bot, "copilot.use"], ["/app/appointments", "Appointments", CalendarDays], ["/app/prescriptions", "Prescriptions", Pill], ["/app/medicines", "Medicine orders", Package, "medicines.order"],
    ["/app/symptoms", "Find a specialist", Stethoscope, "symptoms.analyze"], ["/app/nearby", "Nearby doctors", MapPin], ["/app/referrals", "Referrals", Share2], ["/app/consent", "Consent", ShieldCheck]],
  DOCTOR: [
    ["/app", "Today", LayoutDashboard], ["/app/patients", "Patients", Users], ["/app/appointments", "Appointments", CalendarDays], ["/app/review", "Review values", ClipboardCheck, "extraction.review"],
    ["/app/prescriptions", "Prescription drafts", Pill, "prescription.draft"], ["/app/referrals", "Referrals", Share2], ["/app/followups", "Follow-ups", ClipboardList, "followup.manage"]],
  NURSE: [["/app", "Home", LayoutDashboard], ["/app/patients", "Patients", Users], ["/app/appointments", "Appointments", CalendarDays], ["/app/prescriptions", "Prescription drafts", Pill, "prescription.draft"], ["/app/followups", "Follow-ups", ClipboardList, "followup.manage"]],
  CARE_COORDINATOR: [["/app", "Home", LayoutDashboard], ["/app/patients", "Patients", Users], ["/app/appointments", "Appointments", CalendarDays], ["/app/referrals", "Referrals", Share2], ["/app/followups", "Follow-ups", ClipboardList, "followup.manage"]],
  CAREGIVER: [["/app", "People I care for", Users], ["/app/appointments", "Appointments", CalendarDays], ["/app/referrals", "Referrals", Share2]],
  PHARMACIST: [["/app", "Medicine orders", Package]],
  ADMIN: [["/app", "Overview", LayoutDashboard], ["/app/admin/users", "Users", Users], ["/app/admin/roles", "Roles", SlidersHorizontal], ["/app/admin/audit", "Audit log", ScrollText], ["/app/admin/consents", "Consent", ShieldCheck], ["/app/admin/monitoring", "Monitoring", Activity], ["/app/admin/directory", "Labs and specialties", FlaskConical]],
};

// The sidebar can shrink to icons on a computer. The choice is kept in this browser.
const SMALL = "nav-small", smallListeners = new Set<() => void>();
const readSmall = () => { try { return localStorage.getItem(SMALL) === "1"; } catch { return false; } };
function useSmall() {
  const small = useSyncExternalStore((f) => { smallListeners.add(f); return () => smallListeners.delete(f); }, readSmall, () => false);
  const set = (on: boolean) => { try { localStorage.setItem(SMALL, on ? "1" : "0"); } catch { /* only a preference */ } smallListeners.forEach((f) => f()); };
  return [small, set] as const;
}
// Shorter names where the bottom bar of a phone has little room.
const SHORT: Record<string, string> = { "Digital twin": "Twin", "Find a specialist": "Specialist", "Prescription drafts": "Drafts", "Review values": "Review", "People I care for": "People", "Appointments": "Visits", "Prescriptions": "Medicines", "Medicine orders": "Orders", "Labs and specialties": "Labs" };
const isOn = (href: string, path: string) => (href === "/app" ? path === href : path.startsWith(href));
const fullName = (me: Me) => `${me.role === "DOCTOR" ? "Dr. " : ""}${me.first_name} ${me.last_name}`;

function Navigation({ me, onNavigate, small }: { me: Me; onNavigate?: () => void; small?: boolean }) {
  const path = usePathname(), can = useCan(), { leave } = useSession();
  // On a phone the menu is a dark sheet; on a computer it lies on the page itself.
  const sheet = !!onNavigate, quiet = sheet ? "text-white/75 hover:bg-white/10 hover:text-white" : "text-muted hover:bg-ink/6 hover:text-ink";
  const row = clsx("press relative flex items-center gap-3 rounded-full font-semibold", sheet ? "min-h-13 text-xl" : "min-h-11", small ? "justify-center px-0" : "px-4");
  const item = ([href, label, Icon, permission]: Link_) => {
    if (permission && !can(permission)) return null;
    const on = isOn(href, path);
    return (
      <li key={href}>
        <Link href={href} onClick={onNavigate} aria-current={on ? "page" : undefined} title={small ? label : undefined} className={clsx(row, on ? (sheet ? "text-deep" : "text-glass") : quiet)}>
          {on && <motion.span layoutId={onNavigate ? "nav-phone" : "nav"} className={clsx("absolute inset-0 rounded-full", sheet ? "bg-white" : "bg-ink")} transition={{ type: "spring", damping: 30, stiffness: 350 }} />}
          <Icon className="relative size-5 shrink-0" aria-hidden /><span className={clsx("relative", small && "sr-only")}>{label}</span>
        </Link>
      </li>
    );
  };
  return (
    <nav aria-label="Main" className="flex grow flex-col justify-between gap-6 overflow-y-auto overflow-x-hidden">
      <ul className="space-y-0.5">{NAV[me.role].map(item)}</ul>
      <div className={clsx("border-t pt-3", sheet ? "border-white/15" : "border-ink/15")}>
        <ul>{item(["/app/settings", "Settings", Settings])}</ul>
        <button onClick={leave} title={small ? "Sign out" : undefined} className={clsx(row, "w-full", quiet)}><LogOut className="size-5 shrink-0" aria-hidden /><span className={clsx(small && "sr-only")}>Sign out</span></button>
        {!small && <p className={clsx("px-4 pt-3 text-sm", sheet ? "text-white/70" : "text-muted")}>{fullName(me)}<br />{me.specialty ? words(me.specialty) : words(me.role)}</p>}
      </div>
    </nav>
  );
}

/** The main pages along the bottom of a phone screen; everything else is under More. */
function BottomBar({ me, onMore }: { me: Me; onMore: () => void }) {
  const path = usePathname(), can = useCan();
  const main = NAV[me.role].filter(([, , , permission]) => !permission || can(permission)).slice(0, 4);
  return (
    <nav aria-label="Main pages" className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-30 rounded-full bg-deep/92 p-1.5 text-white shadow-[0_12px_40px_-8px_rgb(10_8_32/0.6)] ring-1 ring-white/12 backdrop-blur-xl lg:hidden">
      <ul className="grid grid-cols-5">
        {main.map(([href, label, Icon]) => {
          const on = isOn(href, path);
          return <li key={href}><Link href={href} aria-current={on ? "page" : undefined} className={clsx("press relative flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-full px-1 text-xs font-semibold", on ? "text-deep" : "text-white/75")}>
            {on && <motion.span layoutId="nav-bottom" className="absolute inset-0 rounded-full bg-white" transition={{ type: "spring", damping: 30, stiffness: 380 }} />}
            <Icon className="relative size-5" aria-hidden /><span className="relative max-w-full truncate">{SHORT[label] ?? label}</span></Link></li>;
        })}
        <li><button onClick={onMore} className="press flex min-h-14 w-full flex-col items-center justify-center gap-0.5 rounded-full text-xs font-semibold text-white/75"><Ellipsis className="size-5" aria-hidden />More</button></li>
      </ul>
    </nav>
  );
}

/** The person signed in: their portrait when they are a patient, initials for staff. */
function Me_({ me }: { me: Me }) {
  const profile = useGet<{ date_of_birth?: string | null; gender?: string | null }>(me.role === "PATIENT" ? "/users/me/profile" : null);
  return (
    <Link href="/app/settings" aria-label={`${fullName(me)}, settings`} className="press grid size-11 place-items-center rounded-full">
      <Avatar size="sm" name={fullName(me)} patient={me.role === "PATIENT"} age={ageFrom(profile.data?.date_of_birth)} gender={profile.data?.gender} />
    </Link>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const { me, state, reload } = useSession();
  const router = useRouter(), path = usePathname();
  const [open, setOpen] = useState(false), [small, setSmall] = useSmall();
  const notices = useGet<{ unread: number }>(me ? "/notifications?limit=1" : null, { refetchInterval: 45_000 });
  useEffect(() => { if (state === "out") router.replace("/login"); }, [state, router]);
  useEffect(() => { if (!open) return; const close = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false); addEventListener("keydown", close); return () => removeEventListener("keydown", close); }, [open]);
  useEffect(() => setOpen(false), [path]);

  if (state === "error") return <main className="mx-auto max-w-xl px-6 py-24"><Notice tone="danger" title="The server is not responding.">Check that the API is running, then load this page again.<br /><Button small variant="quiet" className="mt-3" onClick={() => location.reload()}>Load again</Button></Notice></main>;
  if (!me) return <main className="mx-auto max-w-3xl px-6 py-24"><Loading /></main>;
  const unread = notices.data?.unread ?? 0;
  return (
    <div className={clsx("lg:grid lg:transition-[grid-template-columns] lg:duration-300", small ? "lg:grid-cols-[5.5rem_1fr]" : "lg:grid-cols-[16.5rem_1fr]")}>
      <Field />
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-4 focus:py-2">Skip to content</a>
      <aside className="sticky top-0 hidden h-dvh lg:block">
        <div className="flex h-full flex-col gap-8 overflow-hidden py-6 pl-5 pr-2">
          <div className={clsx("flex items-center", small ? "flex-col gap-3" : "justify-between pl-3")}>
            <Link href="/app" aria-label="Meridian, home">{small ? <svg viewBox="0 0 28 28" className="size-7" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden><ellipse cx="14" cy="14" rx="12" ry="12" /><ellipse cx="14" cy="14" rx="7" ry="12" /><ellipse cx="14" cy="14" rx="2.2" ry="12" stroke="var(--color-eosin)" /></svg> : <Logo />}</Link>
            <button onClick={() => setSmall(!small)} aria-label={small ? "Show menu labels" : "Shrink menu to icons"} aria-pressed={small} className="press grid size-11 place-items-center rounded-full text-muted hover:bg-ink/6 hover:text-ink">
              <ChevronsLeft className={clsx("size-5 transition-transform duration-300", small && "rotate-180")} aria-hidden /></button>
          </div>
          <Navigation me={me} small={small} />
        </div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-1 bg-glass/80 px-3 py-1.5 backdrop-blur-lg lg:pointer-events-none lg:justify-end lg:bg-transparent lg:px-8 lg:pt-5 lg:backdrop-blur-none">
          <Link href="/app" className="press px-1 lg:hidden"><Logo /></Link>
          <div className="flex items-center gap-1 lg:pointer-events-auto lg:rounded-full lg:bg-surface/90 lg:p-1 lg:shadow-[0_6px_24px_-10px_rgb(10_8_32/0.35)] lg:backdrop-blur">
            <ThemeSwitch className="hover:bg-haem-soft" />
            <Link href="/app/notifications" aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"} className="press relative grid size-11 place-items-center rounded-full hover:bg-haem-soft"><Bell className={clsx("size-5", unread > 0 && "nudge")} />{unread > 0 && <span className="absolute right-0.5 top-0.5 grid min-w-5 place-items-center rounded-full bg-eosin-text px-1 text-xs font-bold text-white dark:text-deep">{unread > 99 ? "99+" : unread}</span>}</Link>
            <Me_ me={me} />
          </div>
        </header>
        <AnimatePresence>
          {open && (
            <motion.div role="dialog" aria-modal aria-label="Menu" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 24 }} transition={{ type: "spring", damping: 30, stiffness: 340 }}
              className="fixed inset-0 z-50 flex flex-col gap-5 bg-deep px-4 py-4 text-white lg:hidden">
              <div className="flex items-center justify-between"><Logo /><button autoFocus aria-label="Close menu" className="press grid size-11 place-items-center rounded-full hover:bg-white/10" onClick={() => setOpen(false)}><X /></button></div>
              <Navigation me={me} onNavigate={() => setOpen(false)} />
            </motion.div>
          )}
        </AnimatePresence>
        <motion.main key={path} id="content" initial={{ opacity: 0, y: 22 }} animate={{ opacity: 1, y: 0, transitionEnd: { transform: "none" } }} transition={{ duration: 0.5, ease: [0.2, 0.7, 0.2, 1] }} className="mx-auto max-w-[82rem] px-4 pb-36 pt-6 sm:px-8 lg:-mt-10 lg:pb-24 lg:pl-6 lg:pr-10">
          {!me.verified && <div className="mb-6"><Notice title="Your licence is waiting to be verified">You can set up your profile now. Patients and records open once an administrator has checked your licence. <button className="font-semibold underline" onClick={reload}>Check again</button></Notice></div>}
          {children}
        </motion.main>
      </div>
      <BottomBar me={me} onMore={() => setOpen(true)} />
      <Guide />
    </div>
  );
}

"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AuthFrame } from "@/components/auth-frame";
import { Button, Field, Input, Notice, Select, Tabs, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { isoDay } from "@/lib/format";
import { useSession } from "@/lib/session";

type Kind = "patient" | "caregiver";
const base = {
  first_name: z.string().trim().min(1, "Enter a first name."), last_name: z.string().trim().min(1, "Enter a last name."),
  email: z.email("Enter a valid email address."), phone: z.string().optional(),
  password: z.string().min(10, "Use at least 10 characters.").regex(/[a-z]/, "Add a lower-case letter.").regex(/[A-Z]/, "Add an upper-case letter.").regex(/\d/, "Add a number."),
};
const schemas = {
  patient: z.object({ ...base, date_of_birth: z.string().min(1, "Enter your date of birth."), gender: z.string().min(1, "Choose one."), blood_group: z.string().optional(), allergies: z.string().optional(), medical_history: z.string().optional() }),
  caregiver: z.object(base),
};
type Form = Record<string, string | undefined>;

function RegisterForm({ kind }: { kind: Kind }) {
  const { enter } = useSession();
  const [error, setError] = useState("");
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schemas[kind]) as never });
  const message = (name: string) => errors[name]?.message as string | undefined;
  const submit = handleSubmit(async (form) => {
    setError("");
    const body = Object.fromEntries(Object.entries(form).filter(([, v]) => v));
    try {
      const result = await api<{ access_token: string }>(`/auth/register/${kind}`, "POST", body);
      await enter(result.access_token);
    } catch (e) { setError((e as Error).message); }
  });
  return (
    <form onSubmit={submit} noValidate className="grid gap-5 sm:grid-cols-2">
      {error && <div className="sm:col-span-2"><Notice tone="danger">{error}</Notice></div>}
      {kind === "caregiver" && <div className="sm:col-span-2"><Notice tone="plain">After you register, the patient adds your email under Consent. Until then you see nothing.</Notice></div>}
      <Field label="First name" error={message("first_name")}><Input autoComplete="given-name" {...register("first_name")} /></Field>
      <Field label="Last name" error={message("last_name")}><Input autoComplete="family-name" {...register("last_name")} /></Field>
      <Field label="Email" error={message("email")} className="sm:col-span-2"><Input type="email" autoComplete="username" {...register("email")} /></Field>
      <Field label="Password" hint="10 or more characters, with upper case, lower case and a number." error={message("password")} className="sm:col-span-2"><Input type="password" autoComplete="new-password" {...register("password")} /></Field>
      {kind === "patient" && <>
        <Field label="Date of birth" error={message("date_of_birth")}><Input type="date" max={isoDay()} {...register("date_of_birth")} /></Field>
        <Field label="Gender" error={message("gender")}><Select {...register("gender")}><option value="">Choose</option><option value="FEMALE">Female</option><option value="MALE">Male</option><option value="OTHER">Other</option></Select></Field>
        <Field label="Blood group (optional)"><Select {...register("blood_group")}><option value="">I don&apos;t know</option>{["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((g) => <option key={g}>{g}</option>)}</Select></Field>
        <Field label="Phone (optional)"><Input type="tel" autoComplete="tel" {...register("phone")} /></Field>
        <Field label="Allergies (optional)" hint="Separate with commas." className="sm:col-span-2"><Input {...register("allergies")} /></Field>
        <Field label="Medical history (optional)" className="sm:col-span-2"><Textarea {...register("medical_history")} /></Field>
      </>}
      <p className="text-sm text-muted sm:col-span-2">Creating an account means your details are stored as the <Link href="/privacy" target="_blank" className="font-semibold text-haem underline">privacy notice</Link> describes.</p>
      <Button type="submit" busy={isSubmitting} className="sm:col-span-2">Create account</Button>
    </form>
  );
}

function Register() {
  const asked = useSearchParams().get("as") as Kind | null;
  const [kind, setKind] = useState<Kind>(asked && asked in schemas ? asked : "patient");
  const { state } = useSession();
  const router = useRouter();
  useEffect(() => { if (state === "in") router.replace("/app"); }, [state, router]);
  return (
    <AuthFrame title="Create your account" lead={<>Already registered? <Link href="/login" className="font-semibold text-haem underline">Sign in</Link>. Doctors get their account from the administrator.</>}>
      <Tabs label="Account type" value={kind} onChange={setKind} options={[["patient", "Patient"], ["caregiver", "Caregiver"]]} />
      <RegisterForm key={kind} kind={kind} />
    </AuthFrame>
  );
}
export default function Page() { return <Suspense><Register /></Suspense>; }

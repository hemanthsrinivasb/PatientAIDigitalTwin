"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AuthFrame } from "@/components/auth-frame";
import { Button, Field, Input, Notice } from "@/components/ui";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";

const schema = z.object({ email: z.email("Enter a valid email address."), password: z.string().min(1, "Enter your password.") });
type Result = { access_token?: string; mfa_required?: boolean; challenge?: string };

export default function Login() {
  const { enter, state } = useSession();
  const router = useRouter();
  const [challenge, setChallenge] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm({ resolver: zodResolver(schema) });
  useEffect(() => { if (state === "in") router.replace("/app"); }, [state, router]);

  async function run(request: () => Promise<Result>) {
    setBusy(true); setError("");
    try {
      const result = await request();
      if (result.mfa_required) setChallenge(result.challenge!);
      else await enter(result.access_token!);
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  }
  return (
    <AuthFrame title={challenge ? "Enter your code" : "Sign in"} lead={challenge ? "Open your authenticator app and type the 6-digit code." : <>New here? <Link href="/register" className="font-semibold text-haem underline">Create an account</Link></>}>
      <div className="space-y-5">
        {error && <Notice tone="danger">{error}</Notice>}
        {challenge ? (
          <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); run(() => api("/auth/login/verify", "POST", { challenge, code })); }}>
            <Field label="Code"><Input autoFocus inputMode="numeric" autoComplete="one-time-code" maxLength={7} required value={code} onChange={(e) => setCode(e.target.value)} /></Field>
            <Button type="submit" busy={busy} className="w-full">Verify</Button>
          </form>
        ) : (
          <form className="space-y-5" noValidate onSubmit={handleSubmit((form) => run(() => api("/auth/login", "POST", form)))}>
            <Field label="Email" error={errors.email?.message}><Input type="email" autoComplete="username" {...register("email")} /></Field>
            <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="current-password" {...register("password")} /></Field>
            <Button type="submit" busy={busy} className="w-full">Sign in</Button>
          </form>
        )}
      </div>
    </AuthFrame>
  );
}

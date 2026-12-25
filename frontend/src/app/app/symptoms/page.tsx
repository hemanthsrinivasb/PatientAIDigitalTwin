"use client";
import { redirect } from "next/navigation";
import { PageHead } from "@/components/ui";
import { Symptoms } from "@/features/care";
import { useMe } from "@/lib/session";
export default function Page() {
  const me = useMe();
  if (!me.patient_id) redirect("/app/patients");
  return <><PageHead title="Find a specialist" lead="Mark where it hurts or describe how you feel to see which kind of doctor fits. This does not diagnose." /><Symptoms patientId={me.patient_id} /></>;
}

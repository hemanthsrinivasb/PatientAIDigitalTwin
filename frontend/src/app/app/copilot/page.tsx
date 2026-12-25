"use client";
import { redirect } from "next/navigation";
import { PageHead } from "@/components/ui";
import { Copilot } from "@/features/copilot";
import { useMe } from "@/lib/session";
export default function Page() {
  const me = useMe();
  if (!me.patient_id) redirect("/app/patients");
  return <><PageHead title="Copilot" /><Copilot patientId={me.patient_id} /></>;
}

"use client";
import { redirect } from "next/navigation";
import { PageHead } from "@/components/ui";
import { TwinView } from "@/features/twin";
import { useMe } from "@/lib/session";
export default function Page() {
  const me = useMe();
  if (!me.patient_id) redirect("/app/patients");
  return <><PageHead title="Digital twin" lead="Everything on record, in one place. A solid edge means a clinician has verified it." /><TwinView patientId={me.patient_id} /></>;
}

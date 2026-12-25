"use client";
import { redirect } from "next/navigation";
import { MedicineOrders } from "@/features/pharmacy";
import { useMe } from "@/lib/session";
export default function Page() {
  if (!useMe().patient_id) redirect("/app");
  return <MedicineOrders />;
}

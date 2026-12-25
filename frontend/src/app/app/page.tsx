"use client";
import { AdminHome } from "@/features/admin";
import { PharmacyDesk } from "@/features/pharmacy";
import { DoctorHome, PatientHome, StaffHome } from "@/features/provider";
import { useMe } from "@/lib/session";
export default function Home() {
  const { role } = useMe();
  return role === "PATIENT" ? <PatientHome /> : role === "DOCTOR" ? <DoctorHome /> : role === "PHARMACIST" ? <PharmacyDesk /> : role === "ADMIN" ? <AdminHome /> : <StaffHome />;
}

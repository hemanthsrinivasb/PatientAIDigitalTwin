"use client";
import { useParams } from "next/navigation";
import { Workbench } from "@/features/visits";
export default function Page() { return <Workbench appointmentId={Number(useParams<{ id: string }>().id)} />; }

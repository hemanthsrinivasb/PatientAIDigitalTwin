import { Suspense } from "react";
import { Shell } from "@/components/shell";
export const metadata = { title: "Your workspace", robots: { index: false } };
export default function Layout({ children }: { children: React.ReactNode }) { return <Suspense><Shell>{children}</Shell></Suspense>; }

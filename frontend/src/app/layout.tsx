import type { Metadata, Viewport } from "next";
import "@fontsource-variable/mona-sans/wdth.css";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "./globals.css";
import { Providers } from "@/lib/session";
import { MOTION_SCRIPT } from "@/lib/motion";
import { THEME_SCRIPT } from "@/lib/theme";

export const metadata: Metadata = {
  title: { default: "Meridian, your health record as one picture", template: "%s | Meridian" },
  description: "A patient digital twin and care coordination platform. Every value keeps its source, and a clinician confirms it.",
};
export const viewport: Viewport = { themeColor: "#0a0820" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} /><script dangerouslySetInnerHTML={{ __html: MOTION_SCRIPT }} /></head>
      <body><Providers>{children}</Providers></body>
    </html>
  );
}

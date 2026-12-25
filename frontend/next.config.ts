import type { NextConfig } from "next";

const api = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const dev = process.env.NODE_ENV !== "production";

const policy = [
  "default-src 'self'",
  // Next.js places small inline scripts in the page.
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https://tile.openstreetmap.org",
  "font-src 'self'",
  `connect-src 'self' ${api}${dev ? " ws:" : ""}`,
  "media-src 'self' blob:",
  "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
].join("; ");

const config: NextConfig = {
  output: process.env.STANDALONE ? "standalone" : undefined,
  // A second copy can be built and run without touching the one in use.
  distDir: process.env.NEXT_DIST || ".next",
  poweredByHeader: false,
  outputFileTracingRoot: __dirname,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: policy },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), geolocation=(self), microphone=(self)" },
      ],
    }];
  },
};
export default config;

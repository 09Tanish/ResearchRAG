import type { NextConfig } from "next";

if (process.env.VERCEL_ENV === "production") {
  for (const name of ["APP_ORIGIN", "API_URL", "AUTH_URL"]) {
    const value = process.env[name] ?? "";
    const suffix = name === "AUTH_URL" ? "/auth/v1" : "";
    if (!/^https:\/\/[a-z0-9.-]+(\/auth\/v1)?$/.test(value) ||
        value !== new URL(value).origin + suffix) {
      throw new Error("Invalid production " + name);
    }
  }
  if (!process.env.AUTH_API_KEY?.startsWith("sb_publishable_")) {
    throw new Error("Missing Supabase publishable key");
  }
}

const config: NextConfig = {
  output: process.env.VERCEL ? undefined : "standalone",
  devIndicators: false,
  poweredByHeader: false,
  logging: { incomingRequests: false },
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "same-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'" },
      ],
    }];
  },
};
export default config;

import path from "node:path";
import type { NextConfig } from "next";

/** `/api` înseamnă API-ul de pe același calculator. Pentru altă mașină, pune adresa întreagă: http://192.168.1.20:8000. */
const value = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "");
// 127.0.0.1, nu localhost: pe Windows, localhost încearcă întâi ::1 și pierde 2 secunde la fiecare cerere.
const API_URL = value?.startsWith("http") ? value.replace("//localhost", "//127.0.0.1") : value && "http://127.0.0.1:8000";
const REPO = path.resolve(__dirname, "../..");

const config: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  // gzip ar ține în buffer progresul trimis prin SSE.
  compress: false,
  // Rădăcina e repo-ul: tipurile și datele de test se importă direct din packages/contracts.
  turbopack: { root: REPO },
  outputFileTracingRoot: REPO,
  // Masterul trece prin rewrite-ul de mai jos. Limita implicită de 10 MB l-ar tăia; API-ul acceptă 300 MB pe fișier.
  experimental: { proxyClientMaxBodySize: "1gb", agentUpgrade: false },
  // Regulile pentru agenți sunt în AGENTS.md din rădăcină; Next ar genera încă unul aici.
  agentRules: false,
  // În dev, pagina de aprobare se deschide de pe telefon, prin rețeaua locală.
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*", "172.*.*.*"],
  async redirects() {
    return [{ source: "/", destination: "/piese", permanent: false }];
  },
  // Browserul vorbește mereu cu aceeași adresă. Așa merge și telefonul, fără CORS.
  async rewrites() {
    return API_URL ? [{ source: "/api/:path*", destination: `${API_URL}/:path*` }] : [];
  },
};

export default config;

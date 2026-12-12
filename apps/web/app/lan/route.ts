import { networkInterfaces } from "node:os";
import type { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

/** Adaptoarele virtuale (Docker, WSL, VPN) au și ele IP-uri, dar telefonul nu ajunge la ele. */
const VIRTUAL = /docker|wsl|vethernet|virtual|vmware|vbox|tailscale|zerotier|loopback|^(tun|utun|tap|wg|ppp)/i;
const PRIVATE = /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/;

/** Adresa laptopului în rețeaua locală, pentru codul QR din fereastra de aprobare. Doar în dev; în producție există un domeniu. */
export function GET(req: NextRequest) {
  if (process.env.NODE_ENV === "production" && !process.env.MULTIVERS_LAN) return Response.json({ origin: null });
  const address = Object.entries(networkInterfaces())
    .filter(([name]) => !VIRTUAL.test(name))
    .flatMap(([, list]) => list ?? [])
    .find((a) => a.family === "IPv4" && !a.internal && PRIVATE.test(a.address))?.address;
  return Response.json({ origin: address ? `http://${address}:${req.nextUrl.port || "3000"}` : null });
}

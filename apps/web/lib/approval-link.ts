"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { useQuery } from "./hooks";

/** Cererea de aprobare curentă a piesei. Cât așteptăm artistul, o cerem des, ca răspunsul de pe telefon să apară imediat pe desktop. */
export function useTrackApproval(trackId: string) {
  const [waiting, setWaiting] = useState(false);
  const { data, set } = useQuery(`approval:${trackId}`, () => api.currentApproval(trackId), waiting ? 4000 : 20_000);
  useEffect(() => setWaiting(Boolean(data && !data.submitted_at)), [data]);
  const request = useCallback(async () => {
    const approval = await api.requestApproval(trackId);
    set(approval);
    return approval;
  }, [trackId, set]);
  return { approval: data ?? undefined, request };
}

/**
 * Adresa paginii de pe telefon: `NEXT_PUBLIC_WEB_URL`, dacă e setată (de exemplu http://192.168.1.20:3000).
 * Altfel, pe localhost folosim IP-ul laptopului din rețea, ca telefonul să ajungă la el.
 */
export async function approvalUrl(token: string): Promise<string> {
  const path = `/aprobare/${token}`;
  const fixed = process.env.NEXT_PUBLIC_WEB_URL?.replace(/\/$/, "");
  if (fixed) return fixed + path;
  const { origin, hostname } = window.location;
  if (hostname !== "localhost" && hostname !== "127.0.0.1") return origin + path;
  const lan = await fetch("/lan").then((r) => r.json() as Promise<{ origin: string | null }>).catch(() => null);
  return (lan?.origin ?? origin) + path;
}

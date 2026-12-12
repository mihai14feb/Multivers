"use client";

import { useCallback, useEffect, useState } from "react";
import { api, USES_MOCKS } from "./api";
import { useQuery } from "./hooks";

/**
 * API-ul nu are încă un GET pentru aprobarea curentă a unei piese, deci ținem minte în browser ultimul link cerut.
 * Pe datele de test, piesa demo are deja unul, din `approval.json`.
 */
const storageKey = (trackId: string) => `multivers:aprobare:${trackId}`;
const DEMO_TOKENS: Record<string, string> = USES_MOCKS ? { trk_noapte: "apv_7f3ac912d4e84b1f" } : {};

export function useTrackApproval(trackId: string) {
  const [token, setToken] = useState<string | null>(null);
  useEffect(() => setToken(localStorage.getItem(storageKey(trackId)) ?? DEMO_TOKENS[trackId] ?? null), [trackId]);
  const query = useQuery(token && `approval:${token}`, () => api.approval(token!), 4000);

  const request = useCallback(async () => {
    const approval = await api.requestApproval(trackId);
    localStorage.setItem(storageKey(trackId), approval.token);
    setToken(approval.token);
    return approval;
  }, [trackId]);

  // Un link vechi, de dinainte de repornirea serverului, nu e o eroare de arătat.
  return { approval: query.error ? undefined : query.data, request };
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

import { useMemo, useSyncExternalStore } from "react";

export interface Account { name: string; email: string; channel: string; label: string; photo: string | null }

const KEY = "mv-cont";
const OUT = "mv-cont-iesit";
const subs = new Set<() => void>();
const sub = (f: () => void) => {
  subs.add(f);
  window.addEventListener("storage", f);
  return () => {
    subs.delete(f);
    window.removeEventListener("storage", f);
  };
};

export const demoAccount = (name = "Artist Demo"): Account => ({ name, email: "", channel: "", label: "", photo: null });

export function useAccount(fallback?: string): Account | null {
  const snap = useSyncExternalStore(sub, () => `${localStorage.getItem(OUT) ?? ""}|${localStorage.getItem(KEY) ?? ""}`, () => "|");
  return useMemo(() => {
    const [out, raw] = [snap.slice(0, snap.indexOf("|")), snap.slice(snap.indexOf("|") + 1)];
    if (out) return null;
    if (!raw) return demoAccount(fallback);
    try {
      return { ...demoAccount(fallback), ...(JSON.parse(raw) as Partial<Account>) };
    } catch {
      return demoAccount(fallback);
    }
  }, [snap, fallback]);
}

const ping = () => subs.forEach((f) => f());

export function saveAccount(account: Account) {
  localStorage.setItem(KEY, JSON.stringify(account));
  ping();
}

export function signIn(email: string) {
  localStorage.removeItem(OUT);
  if (email) {
    const raw = localStorage.getItem(KEY);
    localStorage.setItem(KEY, JSON.stringify({ ...(raw ? JSON.parse(raw) : {}), email }));
  }
  ping();
}

export function signOut() {
  localStorage.setItem(OUT, "1");
  ping();
}

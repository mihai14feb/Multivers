import type { ReactNode } from "react";
import { coverFor } from "@/lib/covers";
import { place } from "./card";

interface HeroProps {
  /** Piesa dă culorile inelului și ale luminii. */
  trackId?: string;
  span?: number;
  rows?: number;
  className?: string;
  label: string;
  children: ReactNode;
}

/** Cardul principal al ecranului: inel colorat care se rotește, textură și, de obicei, sculptura. */
export function Hero({ trackId, span = 12, rows, className = "", label, children }: HeroProps) {
  return (
    <section className={`bt-hero ${className}`} style={place(span, rows)} data-tone={trackId ? coverFor(trackId) : undefined} aria-label={label}>
      <div className="bt-hero__in">{children}</div>
    </section>
  );
}

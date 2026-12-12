import type { ReactNode } from "react";

export type LedTone = "on" | "amber" | "off";

export function Led({ tone = "on", pulse }: { tone?: LedTone; pulse?: boolean }) {
  return <i className={`mv-led${tone === "off" ? "" : ` mv-led--${tone}`}${pulse ? " mv-led--pulse" : ""}`} />;
}

/** Pastila de măsurători (BPM, LUFS, ISRC). Doar cifre și coduri, în Geist Mono. */
export function Readout({ label, led, small, children }: { label?: string; led?: LedTone; small?: boolean; children: ReactNode }) {
  return (
    <span className={`mv-tele${small ? " mv-tele--sm" : ""}`}>
      {led && <Led tone={led} />}
      {label && <small>{label}</small>}
      {children}
    </span>
  );
}

export function Equalizer({ paused, className = "" }: { paused?: boolean; className?: string }) {
  return (
    <span className={`mv-eq${paused ? " is-paused" : ""} ${className}`} aria-hidden="true">
      <i /><i /><i /><i />
    </span>
  );
}

export function ProgressBar({ value, label }: { value: number; label: string }) {
  return (
    <span className="mv-bar" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(value)}>
      <span style={{ width: `${value}%` }} />
    </span>
  );
}

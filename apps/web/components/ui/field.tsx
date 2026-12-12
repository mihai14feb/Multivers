"use client";

import { ChevronDown, CircleAlert, Search } from "lucide-react";
import { useId, type CSSProperties, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Icon } from "./icon";
import { Led, type LedTone } from "./readout";

interface Labelled {
  label: string;
  /** Text mic, în dreapta etichetei: numărătoare, unitate. */
  aside?: ReactNode;
  error?: string | null;
}

export function TextField({ label, aside, error, mono, ...rest }: Labelled & { mono?: boolean } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className="mv-field">
      <label className="mv-label" htmlFor={id}>{label}{aside && <span className="mv-value">{aside}</span>}</label>
      <input id={id} className={`mv-input${mono ? " mv-input--mono" : ""}`} aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-e` : undefined} {...rest} />
      {error && <FieldError id={`${id}-e`}>{error}</FieldError>}
    </div>
  );
}

export function TextArea({ label, aside, error, ...rest }: Labelled & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <div className="mv-field">
      <label className="mv-label" htmlFor={id}>{label}{aside && <span className="mv-value">{aside}</span>}</label>
      <textarea id={id} className="mv-textarea" aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-e` : undefined} {...rest} />
      {error && <FieldError id={`${id}-e`}>{error}</FieldError>}
    </div>
  );
}

export function FieldError({ id, children }: { id?: string; children: ReactNode }) {
  return <span id={id} className="mv-help mv-help--error" role="alert"><Icon as={CircleAlert} />{children}</span>;
}

export function SelectField({ label, hideLabel, children, ...rest }: Labelled & { hideLabel?: boolean } & SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId();
  return (
    <div className="mv-field">
      <label className={hideLabel ? "mv-hidden" : "mv-label"} htmlFor={id}>{label}</label>
      <div className="mv-select">
        <select id={id} {...rest}>{children}</select>
        <Icon as={ChevronDown} />
      </div>
    </div>
  );
}

interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  display: string;
  led?: LedTone;
  disabled?: boolean;
  onChange: (value: number) => void;
}

export function Slider({ label, value, min, max, step = 1, display, led = "on", disabled, onChange }: SliderProps) {
  const id = useId();
  return (
    <div className="mv-field">
      <label className="mv-label" htmlFor={id}>
        {label}
        <output className="mv-tele mv-tele--sm" htmlFor={id}><Led tone={led} />{display}</output>
      </label>
      <input
        id={id} type="range" className="mv-range" min={min} max={max} step={step} value={value} disabled={disabled}
        aria-valuetext={display} style={{ "--v": max > min ? (value - min) / (max - min) : 0 } as CSSProperties}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </div>
  );
}

export function Switch({ label, checked, onChange, compact }: { label: ReactNode; checked: boolean; onChange: (v: boolean) => void; compact?: boolean }) {
  return (
    <label className={`mv-check${compact ? " mv-check--compact" : ""}`}>
      {label}
      <input type="checkbox" role="switch" className="mv-switch" checked={checked} onChange={(e) => onChange(e.target.checked)} />
    </label>
  );
}

export function SearchField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="mv-search">
      <Icon as={Search} />
      <input className="mv-input" type="search" placeholder={label} aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}

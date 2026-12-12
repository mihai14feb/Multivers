import { ArrowUpRight, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { Count } from "./count";
import { Icon } from "./icon";

/** Locul în grila de 12 coloane. Pe ecrane înguste, bento.css le rearanjează. */
export const place = (span: number, rows = 1) => ({ "--span": span, "--rows": rows }) as CSSProperties;

interface CardProps {
  title?: ReactNode;
  icon?: LucideIcon;
  /** În dreapta titlului: o pastilă, o stare. */
  aside?: ReactNode;
  span?: number;
  rows?: number;
  className?: string;
  label?: string;
  children?: ReactNode;
}

export function CardHead({ icon, title, aside }: Pick<CardProps, "icon" | "title" | "aside">) {
  return (
    <div className="bt-card__head">
      {icon && <span className="bt-chipicon"><Icon as={icon} /></span>}
      <h2>{title}</h2>
      {aside}
    </div>
  );
}

export function Card({ title, icon, aside, span = 12, rows, className = "", label, children }: CardProps) {
  return (
    <section className={`bt-card ${className}`} style={place(span, rows)} aria-label={label ?? (typeof title === "string" ? title : undefined)}>
      {title && <CardHead icon={icon} title={title} aside={aside} />}
      {children}
    </section>
  );
}

interface StatProps {
  icon: LucideIcon;
  title: string;
  value: number | undefined;
  format?: (n: number) => string;
  text: string;
  /** Bare mici: câte una pe piesă, cea mai mare iese în evidență. */
  bars?: number[];
  amber?: boolean;
  href: string;
  span?: number;
}

/** Cifră mare, cu o explicație scurtă. Tot cardul e link spre ecranul din care vine cifra. */
export function Stat({ icon, title, value, format = String, text, bars, amber, href, span = 3 }: StatProps) {
  const top = Math.max(1, ...(bars ?? []));
  return (
    <Link href={href} className={`bt-card${amber ? " bt-card--amber" : ""}`} style={place(span)}>
      <div className="bt-card__head">
        <span className="bt-chipicon"><Icon as={icon} /></span>
        <h2>{title}</h2>
        <span className="bt-go"><Icon as={ArrowUpRight} /></span>
      </div>
      <div className="bt-stat">
        <div>
          <p className="bt-big">{value === undefined ? "…" : <Count value={value} format={format} />}</p>
          <p className="bt-sub">{text}</p>
        </div>
        {bars && bars.length > 1 && (
          <span className="bt-spark" aria-hidden="true">
            {bars.slice(0, 8).map((v, i) => <i key={i} className={v === top ? "is-top" : undefined} style={{ height: `${Math.max(7, (v / top) * 100)}%`, "--i": i } as CSSProperties} />)}
          </span>
        )}
      </div>
    </Link>
  );
}

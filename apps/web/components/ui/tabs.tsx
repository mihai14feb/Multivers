import Link from "next/link";

export interface TabItem {
  href: string;
  label: string;
  count?: number;
  active?: boolean;
}

/** File care sunt linkuri: fiecare secțiune a piesei are adresa ei. */
export function Tabs({ items, label }: { items: TabItem[]; label: string }) {
  return (
    <nav className="mv-tabs" aria-label={label}>
      {items.map((t) => (
        <Link key={t.href} href={t.href} className="mv-tab" aria-current={t.active ? "page" : undefined}>
          {t.label}
          {t.count !== undefined && <span className="mv-tab__count">{t.count}</span>}
        </Link>
      ))}
    </nav>
  );
}

export interface ChipOption<T extends string> {
  value: T;
  label: string;
}

/** Filtre de tip „una singură activă”. */
export function ChipGroup<T extends string>({ options, value, onChange, label }: { options: ChipOption<T>[]; value: T; onChange: (v: T) => void; label: string }) {
  return (
    <div className="mv-row" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" className="mv-chip" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

import type { ReactNode } from "react";

export function PageHead({ title, lead, actions }: { title: string; lead: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mv-head">
      <div>
        <h1>{title}</h1>
        <p className="mv-lead">{lead}</p>
      </div>
      {actions && <div className="mv-row">{actions}</div>}
    </header>
  );
}

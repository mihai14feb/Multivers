import { CircleAlert, RotateCw, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "./button";
import { Icon } from "./icon";

/** Ecran sau secțiune fără date: spune ce lipsește și ce poți face. */
export function EmptyState({ icon, title, children, action }: { icon: LucideIcon; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="mv-drop mv-empty">
      <span className="mv-thumb"><Icon as={icon} /></span>
      <div><b>{title}</b>{children && <p>{children}</p>}</div>
      {action}
    </div>
  );
}

export function ErrorState({ title = "Datele nu s-au încărcat", message, onRetry }: { title?: string; message: string; onRetry?: () => void }) {
  return (
    <div className="mv-drop mv-empty" role="alert">
      <span className="mv-thumb mv-thumb--error"><Icon as={CircleAlert} /></span>
      <div><b>{title}</b><p>{message}</p></div>
      {onRetry && <Button icon={RotateCw} onClick={onRetry}>Reîncarcă datele</Button>}
    </div>
  );
}

export function Skeleton({ rows = 1, height = 60 }: { rows?: number; height?: number }) {
  return (
    <div className="mv-skeletons" role="status" aria-label="Se încarcă">
      {Array.from({ length: rows }, (_, i) => <span key={i} style={{ height }} />)}
    </div>
  );
}

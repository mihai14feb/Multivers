import { Check, LoaderCircle, X, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Stage } from "@/lib/variants";
import { Icon } from "./icon";

interface BadgeProps {
  tone?: "neutral" | "wait" | "ok" | "live" | "error";
  icon?: LucideIcon;
  children: ReactNode;
}

/** `ok` e verde și înseamnă doar „aprobat”; `error` e roșu; `wait` are punctul galben. */
export function Badge({ tone = "neutral", icon, children }: BadgeProps) {
  const modifier = tone === "neutral" || tone === "wait" ? "" : ` mv-badge--${tone}`;
  const glyph = icon ?? (tone === "ok" ? Check : tone === "error" ? X : tone === "live" ? LoaderCircle : null);
  return (
    <span className={`mv-badge${modifier}`}>
      {tone === "wait" && <span className="mv-badge__dot" />}
      {glyph && <Icon as={glyph} spin={tone === "live" && !icon} />}
      {children}
    </span>
  );
}

const STAGE: Record<Stage, { tone: BadgeProps["tone"]; text: string }> = {
  rendering: { tone: "live", text: "Se randează" },
  failed: { tone: "error", text: "A eșuat" },
  pending: { tone: "wait", text: "În așteptare" },
  approved: { tone: "ok", text: "Aprobat" },
  rejected: { tone: "error", text: "Respins" },
};

/** `feminine` pentru variante: „Aprobată”, „Respinsă”. */
export function StageBadge({ stage, progress, feminine }: { stage: Stage; progress?: number; feminine?: boolean }) {
  const { tone, text } = STAGE[stage];
  const label = !feminine ? text : stage === "approved" ? "Aprobată" : stage === "rejected" ? "Respinsă" : text;
  return <Badge tone={tone}>{stage === "rendering" && progress !== undefined ? `${progress} %` : label}</Badge>;
}

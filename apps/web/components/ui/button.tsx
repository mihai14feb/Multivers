import Link from "next/link";
import { LoaderCircle, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Icon } from "./icon";

export interface ButtonStyle {
  /** `primary` e verdele: unul singur pe ecran, pe acțiunea principală. */
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "md" | "sm";
  icon?: LucideIcon;
  iconFill?: boolean;
  block?: boolean;
  className?: string;
}

function classes({ variant = "secondary", size = "md", block, className }: ButtonStyle, iconOnly: boolean): string {
  return ["mv-btn", `mv-btn--${variant}`, size === "sm" && "mv-btn--sm", block && "mv-btn--block", iconOnly && "mv-btn--icon", className]
    .filter(Boolean)
    .join(" ");
}

type ButtonProps = ButtonStyle & ButtonHTMLAttributes<HTMLButtonElement> & { busy?: boolean; children?: ReactNode };

/** Text: verb + obiect („Aprobă varianta”). Fără text, dă `aria-label` și iese butonul pătrat cu icoană. */
export function Button({ variant, size, icon, iconFill, block, className, busy = false, disabled, children, type = "button", ...rest }: ButtonProps) {
  const glyph = busy ? LoaderCircle : icon;
  return (
    <button
      type={type}
      className={classes({ variant, size, block, className }, !children)}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      title={children ? undefined : rest["aria-label"]}
      {...rest}
    >
      {glyph && <Icon as={glyph} fill={iconFill && !busy} spin={busy} />}
      {children}
    </button>
  );
}

type ButtonLinkProps = ButtonStyle & { href: string; children?: ReactNode; "aria-label"?: string; target?: string; onClick?: () => void };

export function ButtonLink({ variant, size, icon, iconFill, block, className, href, children, ...rest }: ButtonLinkProps) {
  return (
    <Link href={href} rel={rest.target === "_blank" ? "noopener" : undefined} className={classes({ variant, size, block, className }, !children)} {...rest}>
      {icon && <Icon as={icon} fill={iconFill} />}
      {children}
    </Link>
  );
}

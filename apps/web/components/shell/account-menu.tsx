"use client";

import { ChevronDown, LogIn, LogOut, Settings, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "@/components/ui/icon";
import { signOut, type Account } from "@/lib/account";
import { initials } from "@/lib/format";

export function Avatar({ account, size }: { account: Account; size?: "lg" }) {
  return (
    <span className={`bt-avatar${size ? " bt-avatar--lg" : ""}`} aria-hidden="true">
      {account.photo ? <img src={account.photo} alt="" /> : initials(account.name)}
    </span>
  );
}

export function AccountMenu({ account, align, className, label, children }: { account: Account | null; align: "start" | "end"; className?: string; label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const pathname = usePathname();
  const router = useRouter();
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", out);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", out);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const leave = () => {
    signOut();
    setOpen(false);
    router.push("/intra");
  };
  return (
    <div className={`mv-acct mv-acct--${align}`} ref={box}>
      <button type="button" className={`mv-acct__trigger ${className ?? ""}`} aria-expanded={open} aria-haspopup="menu" aria-label={label} onClick={() => setOpen(!open)}>
        {children}
      </button>
      {open && (
        <div className="mv-acct__menu" role="menu">
          {account ? (
            <>
              <div className="mv-acct__who">
                <Avatar account={account} />
                <span><b>{account.name}</b><small>Artist{account.channel ? ` · ${account.channel}` : ""}</small></span>
              </div>
              <Link role="menuitem" href="/cont" className="mv-acct__item"><Icon as={UserRound} />Deschide profilul</Link>
              <Link role="menuitem" href="/setari" className="mv-acct__item"><Icon as={Settings} />Deschide setările</Link>
              <button role="menuitem" type="button" className="mv-acct__item" onClick={leave}><Icon as={LogOut} />Ieși din cont</button>
            </>
          ) : (
            <>
              <div className="mv-acct__who"><span><b>Nu ești autentificat</b><small>Intră ca să aprobi și să lansezi</small></span></div>
              <Link role="menuitem" href="/intra" className="mv-acct__item is-main"><Icon as={LogIn} />Intră în cont</Link>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export const Chevron = () => <Icon as={ChevronDown} className="mv-acct__chev" />;

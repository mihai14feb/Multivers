"use client";

import { Check, CircleAlert, Info, X } from "lucide-react";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { Icon } from "./icon";

interface ToastInput {
  tone?: "info" | "ok" | "error";
  title: string;
  text?: string;
  action?: { label: string; onClick: () => void };
}
interface ToastItem extends ToastInput {
  id: number;
}

const ToastContext = createContext<(toast: ToastInput) => void>(() => undefined);
export const useToast = () => useContext(ToastContext);

const ICONS = { info: Info, ok: Check, error: CircleAlert };

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const close = useCallback((id: number) => setItems((list) => list.filter((t) => t.id !== id)), []);
  const show = useCallback((toast: ToastInput) => {
    const id = next.current++;
    setItems((list) => [...list.slice(-2), { ...toast, id }]);
    // Erorile și mesajele cu acțiune rămân mai mult, ca să apuci să le citești.
    setTimeout(() => close(id), toast.tone === "error" || toast.action ? 9000 : 5000);
  }, [close]);
  const value = useMemo(() => show, [show]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="mv-toasts" aria-live="polite" role="status">
        {items.map((t) => (
          <div key={t.id} className={`mv-toast${t.tone && t.tone !== "info" ? ` mv-toast--${t.tone}` : ""}`}>
            <span className="mv-toast__icon"><Icon as={ICONS[t.tone ?? "info"]} /></span>
            <div className="mv-toast__body">
              <p className="mv-toast__title">{t.title}</p>
              {t.text && <p className="mv-toast__text">{t.text}</p>}
              {t.action && (
                <div className="mv-toast__actions">
                  <button type="button" className="mv-toast__action" onClick={() => { t.action!.onClick(); close(t.id); }}>{t.action.label}</button>
                </div>
              )}
            </div>
            <button type="button" className="mv-toast__close" aria-label="Închide mesajul" onClick={() => close(t.id)}><Icon as={X} /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

"use client";

import { Check, Copy, ExternalLink, X } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { approvalUrl } from "@/lib/approval-link";
import { formatDay } from "@/lib/format";
import type { Approval } from "@/lib/types";

/** Linkul pentru artist: de scanat cu telefonul sau de copiat. */
export function ApprovalDialog({ approval, onClose }: { approval: Approval; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);
  useEffect(() => {
    let live = true;
    void approvalUrl(approval.token).then((u) => live && setUrl(u));
    return () => {
      live = false;
    };
  }, [approval.token]);

  const copy = async () => {
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      // Fără HTTPS, browserul nu dă acces la clipboard: selectăm textul, ca să-l copiezi tu.
      field.current?.select();
    }
  };

  return (
    <dialog ref={dialog} className="mv-dialog" aria-labelledby="aprobare-titlu" onClose={onClose}>
      <div className="mv-dialog__head">
        <div>
          <h2 className="mv-h2" id="aprobare-titlu">Trimite linkul artistului</h2>
          <p className="mv-sub">Valabil până {formatDay(approval.expires_at)} Se deschide pe telefon, fără cont.</p>
        </div>
        <Button variant="ghost" size="sm" icon={X} aria-label="Închide fereastra" onClick={() => dialog.current?.close()} />
      </div>
      <div className="mv-stack">
        <div className="mv-qr">
          {url ? <QRCodeSVG value={url} size={200} marginSize={0} level="M" title="Cod QR cu linkul de aprobare" /> : <span style={{ height: 200 }} />}
        </div>
        <input ref={field} className="mv-input mv-input--mono" readOnly value={url ?? "Pregătim linkul…"} aria-label="Linkul de aprobare" onFocus={(e) => e.target.select()} />
        <div className="mv-card__actions">
          <Button icon={copied ? Check : Copy} disabled={!url} onClick={() => void copy()}>{copied ? "Link copiat" : "Copiază linkul"}</Button>
          <ButtonLink icon={ExternalLink} href={`/aprobare/${approval.token}`} target="_blank">Deschide pagina</ButtonLink>
        </div>
      </div>
    </dialog>
  );
}

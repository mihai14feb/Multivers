"use client";

import { Check, Copy, ExternalLink, Send, X } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Seal } from "@/components/ui/seal";
import { USES_MOCKS } from "@/lib/api";
import { approvalUrl } from "@/lib/approval-link";
import { formatDay, plural } from "@/lib/format";
import type { Approval } from "@/lib/types";
import { useTrack } from "./track-context";

/** Linkul pentru artist, de scanat sau de copiat. Când vine răspunsul de pe telefon, codul QR se schimbă în sigiliul semnăturii. */
export function ApprovalDialog() {
  // Stă lângă ecrane, nu în buton: butonul dispare când artistul aprobă tot, iar răspunsul trebuie să rămână pe ecran.
  const { asked, closeAsked } = useTrack();
  return asked && <AskedDialog key={asked.token} approval={asked} onClose={closeAsked} />;
}

function AskedDialog({ approval, onClose }: { approval: Approval; onClose: () => void }) {
  const { track, approval: latest, releasable, refresh } = useTrack();
  const dialog = useRef<HTMLDialogElement>(null);
  const now = latest?.token === approval.token ? latest : approval;
  const answered = now.submitted_at !== null;

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);
  // Variantele și clipurile își schimbă și ele starea, ca butonul de aici să știe ce urmează.
  useEffect(() => {
    if (answered) void refresh();
  }, [answered, refresh]);

  return (
    <dialog ref={dialog} className="mv-dialog" aria-labelledby="aprobare-titlu" onClose={onClose}>
      <div className="mv-dialog__head">
        <div>
          <h2 className="mv-h2" id="aprobare-titlu">{answered ? "Artistul a răspuns" : "Trimite linkul artistului"}</h2>
          <p className="mv-sub">{answered ? track.title : `Valabil până ${formatDay(approval.expires_at)} Se deschide pe telefon, fără cont.`}</p>
        </div>
        <Button variant="ghost" size="sm" icon={X} aria-label="Închide fereastra" onClick={() => dialog.current?.close()} />
      </div>
      {answered ? (
        <Answer approval={now}>
          {releasable
            ? <ButtonLink variant="primary" block icon={Send} href={`/piese/${track.id}/lansare`} onClick={onClose}>Pregătește lansarea</ButtonLink>
            : <Button block onClick={() => dialog.current?.close()}>Închide fereastra</Button>}
        </Answer>
      ) : <Invite token={approval.token} />}
    </dialog>
  );
}

function Invite({ token }: { token: string }) {
  const field = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    let live = true;
    void approvalUrl(token).then((u) => live && setUrl(u));
    return () => {
      live = false;
    };
  }, [token]);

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
    <div className="mv-stack">
      <div className="mv-qr">
        {url ? <QRCodeSVG value={url} size={200} marginSize={0} level="M" title="Cod QR cu linkul de aprobare" /> : <span style={{ height: 200 }} />}
      </div>
      <p className="bt-st bt-st--wait bt-wait" role="status"><i />Așteptăm răspunsul artistului. Apare aici singur.</p>
      <input ref={field} className="mv-input mv-input--mono" readOnly value={url ?? "Pregătim linkul…"} aria-label="Linkul de aprobare" onFocus={(e) => e.target.select()} />
      <div className="mv-card__actions">
        <Button icon={copied ? Check : Copy} disabled={!url} onClick={() => void copy()}>{copied ? "Link copiat" : "Copiază linkul"}</Button>
        <ButtonLink icon={ExternalLink} href={`/aprobare/${token}`} target="_blank">Deschide pagina</ButtonLink>
      </div>
    </div>
  );
}

function Answer({ approval, children }: { approval: Approval; children: React.ReactNode }) {
  const count = (decision: string) => approval.items.filter((i) => i.decision === decision).length;
  const yes = count("approved");
  const no = count("rejected");
  return (
    <div className="mv-stack bt-answer">
      {approval.signature && <Seal signature={approval.signature} size={216} />}
      <p className="bt-answer__sum" role="status">
        {yes > 0 && <b>{plural(yes, "variantă aprobată", "variante aprobate")}</b>}
        {no > 0 && <span>{plural(no, "respinsă", "respinse")}</span>}
      </p>
      {approval.signature && <p className="mv-sub">{USES_MOCKS ? "Semnătură demo, pe datele de test." : "Semnat cu ML-DSA-65. Artistul vede același sigiliu pe telefon."}</p>}
      {children}
    </div>
  );
}

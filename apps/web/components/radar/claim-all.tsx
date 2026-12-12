"use client";

import { BadgeCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ProgressBar } from "@/components/ui/readout";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { plural } from "@/lib/format";
import { compactPlural } from "@/lib/overview";
import { forEachVideo, tally } from "@/lib/radar";
import type { RadarVideo } from "@/lib/types";

const ofAll = (n: number) => (n === 1 ? "videoul confirmat" : `cele ${n} confirmate`);

/** Revendică dintr-odată videourile confirmate din lista filtrată. Cere o confirmare, apoi arată cât a mers. */
export function ClaimAll({ videos, onStart, onDone }: { videos: RadarVideo[]; onStart: () => void; onDone: () => void }) {
  // Lista se reîmprospătează singură; revendicăm exact ce a văzut omul când a deschis fereastra.
  const [batch, setBatch] = useState<RadarVideo[] | null>(null);
  if (videos.length === 0 && !batch) return null;
  return (
    <>
      <Button size="sm" icon={BadgeCheck} onClick={() => { onStart(); setBatch(videos); }}>Revendică {ofAll(videos.length)}</Button>
      {batch && <ClaimDialog videos={batch} onDone={onDone} onClose={() => setBatch(null)} />}
    </>
  );
}

function ClaimDialog({ videos, onDone, onClose }: { videos: RadarVideo[]; onDone: () => void; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const sending = useRef(false);
  const [claimed, setClaimed] = useState<number | null>(null);
  const toast = useToast();
  const running = claimed !== null;
  const one = videos.length === 1;
  const { views, channels } = tally(videos);
  const reuploads = videos.filter((v) => v.variant_type === "original").length;

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  const claim = async () => {
    if (sending.current) return;
    sending.current = true;
    setClaimed(0);
    const { done, failed } = await forEachVideo(videos, (v) => api.radarAction(v.id, "claim"), () => setClaimed((n) => (n ?? 0) + 1));
    sending.current = false;
    onDone();
    if (failed > 0) toast({ tone: "error", title: plural(failed, "video nu s-a revendicat", "videouri nu s-au revendicat"), text: `${failed === 1 ? "A" : "Au"} rămas la „De verificat”. Încearcă din nou.` });
    else toast({ tone: "ok", title: plural(done, "video revendicat", "videouri revendicate"), text: "Le găsești sub „Rezolvate”." });
    onClose();
  };

  // La Escape apăsat de mai multe ori, Chrome închide fereastra oricum. Cât se trimit cererile, o deschidem la loc.
  const close = () => (sending.current ? dialog.current?.showModal() : onClose());

  return (
    <dialog ref={dialog} className="mv-dialog" aria-labelledby="revendica-titlu" onClose={close} onCancel={(e) => running && e.preventDefault()}>
      <div className="mv-dialog__head"><h2 id="revendica-titlu" className="mv-h2">Revendici {ofAll(videos.length)}?</h2></div>
      <div className="mv-stack">
        <p className="mv-sub">
          {plural(videos.length, "video", "videouri")} de pe {plural(channels, "canal", "canale")}, cu {compactPlural(views, "vizualizare", "vizualizări")}. Radarul a recunoscut piesa în sunetul {one ? "lui" : "fiecăruia"}.
          {reuploads > 0 && !one && (reuploads === 1 ? " Unul e o reîncărcare a originalului." : ` ${reuploads} sunt reîncărcări ale originalului.`)}
        </p>
        <p className="mv-sub">{one ? "Îl marchezi" : "Le marchezi"} pentru revendicare prin Content ID, iar {one ? "videoul rămâne" : "videourile rămân"} online. Candidații neconfirmați nu sunt atinși.</p>
        {running && <div className="rd-claim" role="status"><ProgressBar value={(claimed / videos.length) * 100} label="Videouri revendicate" /><span>{claimed} din {videos.length}</span></div>}
        <div className="mv-card__actions rd-claim__actions">
          <Button variant="primary" icon={BadgeCheck} busy={running} onClick={() => void claim()}>{one ? "Revendică videoul" : "Revendică videourile"}</Button>
          <Button variant="ghost" disabled={running} onClick={() => dialog.current?.close()}>Renunță</Button>
        </div>
      </div>
    </dialog>
  );
}

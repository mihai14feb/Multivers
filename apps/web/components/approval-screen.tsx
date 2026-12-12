"use client";

import { Check, LoaderCircle, Pause, Play, Send, ShieldCheck, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Backdrop } from "@/components/shell/studio-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { ProgressBar } from "@/components/ui/readout";
import { Seal } from "@/components/ui/seal";
import { Sculpture } from "@/components/ui/sculpture";
import { ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api, USES_MOCKS } from "@/lib/api";
import { variantStream } from "@/lib/demo-audio";
import { formatAgo, formatDay, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { beatLevel } from "@/lib/motion";
import type { Approval, ApprovalDecision, ApprovalDecisionIn } from "@/lib/types";
import { usePreview } from "@/lib/use-preview";
import { VARIANT_LABEL } from "@/lib/variants";

/** Pagina artistului: se deschide pe telefon, din link, fără cont. */
export function ApprovalScreen({ token }: { token: string }) {
  const { data: approval, error, reload, set } = useQuery(`approval:${token}`, () => api.approval(token));
  return (
    <main className="mv-phone">
      <Backdrop />
      <div className="bt-brand"><span className="bt-logo" aria-hidden="true"><i /><i /><i /><i /></span><b>Multivers</b></div>
      {approval ? <Review approval={approval} onSent={set} /> : error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Skeleton rows={4} height={72} />}
    </main>
  );
}

function Review({ approval, onSent }: { approval: Approval; onSent: (approval: Approval) => void }) {
  const trackId = approval.track_id;
  const track = useQuery(`track:${trackId}`, () => api.track(trackId));
  const variants = useQuery(`variants:${trackId}`, () => api.variants(trackId), 10_000);
  const toast = useToast();
  const preview = usePreview((message) => toast({ tone: "error", title: "Varianta nu se aude", text: message }));
  const [choices, setChoices] = useState<Record<string, ApprovalDecision>>({});
  const [busy, setBusy] = useState(false);

  /** Ce se aude acum: îi dă sculpturii mișcarea variantei și pulsul pe tempo-ul ei. */
  const heard = variants.data?.find((v) => v.id === preview.key);
  const bpm = heard?.bpm ?? track.data?.bpm ?? 120;
  const since = useRef<number | null>(null);
  useEffect(() => {
    since.current = preview.playing ? performance.now() : null;
  }, [preview.playing]);
  const level = useCallback(() => (since.current === null ? 0 : beatLevel((performance.now() - since.current) / 1000, bpm)), [bpm]);

  const closed = approval.submitted_at !== null;
  const expired = !closed && Date.parse(approval.expires_at) < Date.now();
  // Deciziile mai vechi rămân bifate, ca răspunsul nou să nu le șteargă.
  const decisionOf = (variantId: string): ApprovalDecision => {
    const item = approval.items.find((i) => i.variant_id === variantId)!;
    if (closed) return item.decision;
    const earlier = item.decision === "pending" ? variants.data?.find((v) => v.id === variantId)?.approval : item.decision;
    return choices[variantId] ?? earlier ?? "pending";
  };
  const isReady = (variantId: string) => variants.data?.find((v) => v.id === variantId)?.status === "ready";
  const open = approval.items.filter((i) => isReady(i.variant_id) && decisionOf(i.variant_id) === "pending").length;

  const rendering = approval.items.filter((i) => ["queued", "processing"].includes(variants.data?.find((v) => v.id === i.variant_id)?.status ?? "")).length;
  const failure = (!track.data && track.error) || (!variants.data && variants.error);
  const hint = () => {
    if (expired) return "Linkul a expirat. Cere unul nou de la label.";
    const until = ` Răspunde până ${formatDay(approval.expires_at).replace(/\.$/, "")}.`;
    if (open > 0) return `Mai ai ${plural(open, "variantă", "variante")} de ascultat.${until}`;
    if (!answered && variants.data && rendering === 0) return "Variantele nu s-au randat. Cere un link nou de la label.";
    if (!answered) return `Variantele se randează încă. Revino puțin mai târziu.${until}`;
    // Răspunsul se trimite o singură dată, deci spunem ce rămâne pe dinafară.
    if (rendering > 0) return `${plural(rendering, "variantă se randează", "variante se randează")} încă și ${rendering === 1 ? "rămâne" : "rămân"} fără răspuns dacă trimiți acum.${until}`;
    return `Ai răspuns la toate variantele gata.${until}`;
  };

  const submit = async () => {
    const decisions = approval.items
      .map((i): ApprovalDecisionIn => ({ variant_id: i.variant_id, decision: decisionOf(i.variant_id) }))
      .filter((d) => d.decision !== "pending");
    setBusy(true);
    try {
      const sent = await api.submitApproval(approval.token, { decisions: decisions as [ApprovalDecisionIn, ...ApprovalDecisionIn[]] }).catch(async (e: unknown) => {
        // Pe o rețea slabă, răspunsul poate ajunge la server, iar confirmarea să se piardă: întrebăm serverul înainte să spunem că n-a plecat.
        const now = await api.approval(approval.token).catch(() => null);
        if (now?.submitted_at) return now;
        throw e;
      });
      onSent(sent);
      preview.stop();
      window.scrollTo({ top: 0 });
    } catch (e) {
      toast({ tone: "error", title: "Răspunsul nu a plecat", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const answered = approval.items.length > 0 && approval.items.some((i) => decisionOf(i.variant_id) !== "pending");

  return (
    <>
      <Hero trackId={trackId} className="bt-hero--phone" label={approval.track_title}>
        <Sculpture trackId={trackId} params={heard?.params} level={level} />
        <p className="bt-hero__tag">{approval.requested_by} · {formatAgo(approval.requested_at)}</p>
        <h1 className="bt-hero__title">{approval.track_title}</h1>
      </Hero>
      {closed ? (
        <section className="bt-card bt-sealed--phone" role="status">
          {approval.signature && <Seal signature={approval.signature} size={176} />}
          <div className="mv-row"><Icon as={ShieldCheck} /><h2 className="mv-h2">Răspunsul tău a ajuns la label</h2></div>
          <p className="mv-sub">Trimis {formatDay(approval.submitted_at!)}{USES_MOCKS ? ", cu semnătură demo. Cea reală, ML-DSA-65, vine din API." : " și semnat cu ML-DSA-65, ca nimeni să nu-l poată schimba."} Dacă te răzgândești, cere un link nou.</p>
        </section>
      ) : (
        <p className="mv-muted">Ascultă variantele și spune care pot ieși oficial. Clipurile lor urmează aceeași decizie.</p>
      )}
      {failure && <ErrorState message={failure} onRetry={() => void Promise.all([track.reload(), variants.reload()])} />}
      <div className="mv-stack" style={{ gap: "var(--space-3)" }}>
        {approval.items.map(({ variant_id, variant_type }) => {
          const variant = variants.data?.find((v) => v.id === variant_id);
          const name = VARIANT_LABEL[variant_type];
          const decision = decisionOf(variant_id);
          const current = preview.key === variant_id;
          return (
            <article key={variant_id} className="mv-mrow bt-card">
              <button
                type="button" className={`mv-play${current && preview.playing ? " is-on" : ""}`} aria-label={current && preview.playing ? `Oprește ${name}` : `Ascultă ${name}`} aria-busy={current && preview.loading}
                disabled={!track.data || !isReady(variant_id)} onClick={() => preview.toggle(variant_id, () => variantStream(track.data!, variant!))}
              >
                {current && preview.loading ? <Icon as={LoaderCircle} spin /> : <Icon as={current && preview.playing ? Pause : Play} fill />}
              </button>
              <div>
                <b>{name}</b>
                <div className="mv-meta">
                  {!variant ? <span>…</span> : !isReady(variant_id) ? <span>{variant.status === "failed" ? "randarea a eșuat" : "se randează încă"}</span> : (
                    <>{variant.duration_sec && <span>{formatTime(variant.duration_sec)}</span>}{variant.bpm && <span>{Math.round(variant.bpm)} BPM</span>}</>
                  )}
                </div>
              </div>
              {closed ? (
                <Badge tone={decision === "approved" ? "ok" : decision === "rejected" ? "error" : "wait"}>{decision === "approved" ? "Aprobată" : decision === "rejected" ? "Respinsă" : "Fără răspuns"}</Badge>
              ) : (
                <div className="mv-yesno" role="group" aria-label={`Decizia pentru ${name}`}>
                  <button type="button" className="is-no" aria-label={`Respinge ${name}`} aria-pressed={decision === "rejected"} disabled={!isReady(variant_id) || expired} onClick={() => setChoices({ ...choices, [variant_id]: "rejected" })}><Icon as={X} /></button>
                  <button type="button" className="is-yes" aria-label={`Aprobă ${name}`} aria-pressed={decision === "approved"} disabled={!isReady(variant_id) || expired} onClick={() => setChoices({ ...choices, [variant_id]: "approved" })}><Icon as={Check} /></button>
                </div>
              )}
              {current && preview.playing && <ProgressBar value={preview.progress * 100} label={`Cât ai ascultat din ${name}`} />}
            </article>
          );
        })}
      </div>
      {!closed && (
        <footer className="mv-phone__foot">
          <p className="mv-sub" style={{ margin: 0 }}>
            {hint()}
          </p>
          <Button variant="primary" block icon={Send} busy={busy} disabled={expired || open > 0 || !answered || !variants.data} onClick={() => void submit()}>Trimite răspunsul</Button>
        </footer>
      )}
    </>
  );
}

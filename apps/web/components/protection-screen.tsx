"use client";

import { AudioWaveform, BadgeCheck, Bot, CircleDollarSign, Download, ExternalLink, FileWarning, ShieldCheck, ShieldX, Signature } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type CSSProperties } from "react";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { SelectField } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { ProgressBar } from "@/components/ui/readout";
import { ChipGroup } from "@/components/ui/tabs";
import { Seal } from "@/components/ui/seal";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatAgo, formatCompact, formatNumber, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { atStake, CLONE_LABEL, decideClone, evidence, FINAL, licenseSample, loadProtection, lostEur, prioritize, samplesByRisk, SENT, statusOf, STEP_LABEL, unlicensed, type CaseStatus, type Clone, type CloneAction, type Protection, type SampleCheck, type Signer, type Step } from "@/lib/protection";

export function ProtectionScreen({ trackId }: { trackId: string | null }) {
  const router = useRouter();
  const tracks = useQuery("tracks", api.tracks);
  const { data, error, reload, set } = useQuery("protectie", loadProtection, 30_000);
  const [choice, setChoice] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("open");
  const all = prioritize(data?.clones ?? []);
  const clones = all.filter((c) => filter === "all" || (filter === "open") === (statusOf(c) !== "rezolvat"));
  const selected = all.find((c) => c.youtube_id === choice) ?? clones[0] ?? all[0];
  const current = trackId ?? Object.keys(data?.samples ?? {})[0] ?? tracks.data?.[0]?.track.id ?? null;
  const sure = all.filter((c) => c.verdict === "clona");

  return (
    <>
      <PageHead
        title="Protecție"
        lead="Clone AI ale vocii și sample-uri fără licență, prinse înainte să coste."
        actions={
          <SelectField label="Piesa" hideLabel value={current ?? ""} onChange={(e) => router.replace(`/protectie?piesa=${e.target.value}`)}>
            {tracks.data?.map(({ track }) => <option key={track.id} value={track.id}>{track.title}</option>)}
          </SelectField>
        }
      />
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !data ? <Skeleton rows={5} /> : (
        <div className="bt-grid">
            <Hero span={8} className="bt-hero--radar mv-hero--compact" label="Clone AI pe scurt">
              <div>
                <p className="bt-hero__tag">{data.artist ?? "Artistul"}{data.demo && " · date demo"}</p>
                <h2 className="bt-hero__title"><Count value={sure.length} format={(n) => plural(n, "clonă AI", "clone AI")} /> ale vocii</h2>
                <p className="bt-sub"><Count value={atStake(all)} format={(n) => `${formatNumber(n)} €`} /> în joc · <Count value={all.filter((c) => statusOf(c) === "rezolvat").length} /> din {all.length} rezolvate</p>
              </div>
              {data.signature && <Seal signature={data.signature.signature} size={124} />}
            </Hero>
            <Catalog report={data} />
          <div className="bt-col" style={place(8)}>
            <section className="bt-card" aria-label="Clone AI găsite">
              <CardHead icon={Bot} title="Clone AI găsite" aside={<ChipGroup label="Filtrează clonele" options={FILTERS} value={filter} onChange={setFilter} />} />
              {clones.length === 0 ? (
                <EmptyState icon={ShieldCheck} title={filter === "open" ? "Totul e rezolvat" : "Nimic aici"} />
              ) : (
                <div className="mv-tablewrap">
                  <table className="mv-table">
                    <thead><tr><th scope="col">Video</th><th scope="col">Stare</th><th scope="col">Scor</th><th scope="col" className="mv-num">€ pierduți</th></tr></thead>
                    <tbody>
                      {clones.map((c) => (
                        <tr key={c.youtube_id} className={`is-clickable${c.youtube_id === selected?.youtube_id ? " is-selected" : ""}`} onClick={() => setChoice(c.youtube_id)}>
                          <td><button type="button" className="mv-cell-title mv-cell-title--wrap mv-cellbtn" aria-pressed={c.youtube_id === selected?.youtube_id}><b>{c.title}</b><span>{c.channel}</span></button></td>
                          <td className="mv-nowrap"><CaseBadge clone={c} /></td>
                          <td><span className="mv-score"><ProgressBar value={c.score} label="Scor" /><span className="mv-mono">{c.score}</span></span></td>
                          <td className="mv-num">{formatNumber(lostEur(c.views))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
          <div className="bt-col" style={place(4)}>
            {selected && <CloneDetail key={selected.youtube_id} clone={selected} report={data} onReport={(r) => { set(r); setChoice(selected.youtube_id); }} />}
          </div>
          <Samples trackId={current} title={tracks.data?.find((t) => t.track.id === current)?.track.title} check={current ? data.samples[current] : undefined} onReport={set} />
        </div>
      )}
    </>
  );
}

function download(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}

const SIGNERS: { value: Signer; label: string }[] = [{ value: "label", label: "Label" }, { value: "artist", label: "Artist" }];

type Filter = "open" | "done" | "all";
const FILTERS: { value: Filter; label: string }[] = [{ value: "open", label: "De rezolvat" }, { value: "done", label: "Rezolvate" }, { value: "all", label: "Toate" }];
const ICON: Record<CloneAction, typeof Signature> = { licenta: Signature, eliminare: ShieldX, venituri: CircleDollarSign };
const STEPS: CaseStatus[] = ["nou", "trimis", "rezolvat"];
const STEP_NAME: Record<CaseStatus, string> = { nou: "Nou", trimis: "Trimis", rezolvat: "Rezolvat" };

function CaseBadge({ clone }: { clone: Clone }) {
  const status = statusOf(clone);
  const action = clone.decision?.action;
  if (status === "nou" || !action) return <Badge tone={clone.verdict === "clona" ? "wait" : "neutral"}>{CLONE_LABEL[clone.verdict]}</Badge>;
  return <span className="mv-decided" key={status}><Badge tone={status === "rezolvat" ? "ok" : "neutral"} icon={status === "rezolvat" ? BadgeCheck : ICON[action]}>{status === "rezolvat" ? FINAL[action] : SENT[action]}</Badge></span>;
}

function Timeline({ clone }: { clone: Clone }) {
  const at = STEPS.indexOf(statusOf(clone));
  return (
    <div className="mv-case">
      <ol className="mv-steps">{STEPS.map((s, i) => <li key={s} className={i < at ? "is-done" : i === at ? "is-now" : ""}><i />{STEP_NAME[s]}</li>)}</ol>
      {clone.history && clone.history.length > 0 && (
        <ul className="mv-history">
          {[...clone.history].reverse().map((h, i) => <li key={h.at + h.action} style={{ "--row": i } as CSSProperties}><b>{STEP_LABEL[h.action]}</b><span>{h.by} · {formatAgo(h.at)}{h.verified && " · ML-DSA-65"}</span></li>)}
        </ul>
      )}
    </div>
  );
}

function CloneDetail({ clone, report, onReport }: { clone: Clone; report: Protection; onReport: (r: Protection) => void }) {
  const toast = useToast();
  const [by, setBy] = useState<Signer>("label");
  const [busy, setBusy] = useState<Step | null>(null);
  const decide = async (action: Step) => {
    setBusy(action);
    try {
      onReport(await decideClone(clone.youtube_id, action, by));
      toast({ title: action === "rezolvat" && clone.decision ? FINAL[clone.decision.action] : STEP_LABEL[action], text: `${clone.title} · semnat ML-DSA-65` });
    } catch (e) {
      toast({ tone: "error", title: "Decizia nu s-a semnat", text: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };
  const d = clone.decision;
  const status = statusOf(clone);
  const act = (action: CloneAction, text: string, primary?: boolean) => (
    <Button variant={primary ? "primary" : "secondary"} block={primary} icon={ICON[action]} busy={busy === action} disabled={busy !== null || status === "rezolvat" || d?.action === action} onClick={() => void decide(action)}>{text}</Button>
  );
  return (
    <section className="bt-card mv-detail" aria-label="Clona selectată">
      <div>
        <h2 className="mv-h2 mv-h2--clone">{clone.title}</h2>
        <p className="mv-sub">{clone.channel}</p>
      </div>
      {status !== "rezolvat" && <ChipGroup label="Cine semnează" options={SIGNERS} value={by} onChange={setBy} />}
      <div className="mv-stack" style={{ gap: "var(--space-2)" }}>
        {status === "trimis" && d
          ? <Button variant="primary" block icon={BadgeCheck} busy={busy === "rezolvat"} disabled={busy !== null} onClick={() => void decide("rezolvat")}>Marchează: {FINAL[d.action].toLowerCase()}</Button>
          : act("venituri", "Revendică veniturile", status === "nou")}
        <div className="mv-card__actions">
          {status === "trimis" && act("venituri", "Revendică veniturile")}
          {act("licenta", "Licențiază clona")}
          {act("eliminare", "Cere eliminarea")}
          <Button variant="ghost" icon={Download} onClick={() => download(`dovada-${clone.youtube_id}.json`, evidence(report, clone))}>Descarcă dovada</Button>
          {/^https:\/\//.test(clone.url) && <a className="mv-btn mv-btn--ghost" href={clone.url} target="_blank" rel="noreferrer"><Icon as={ExternalLink} />Vezi pe YouTube</a>}
        </div>
      </div>
      <Timeline clone={clone} />
      <ul className="mv-reasons">{clone.reasons.map((r, i) => <li key={r} style={{ "--row": i } as CSSProperties}>{r}</li>)}</ul>
    </section>
  );
}

function Catalog({ report }: { report: Protection }) {
  const sig = report.signature;
  const passports = report.passports ?? [];
  return (
    <section className="bt-card mv-catalog" style={place(4)} aria-label="Catalogul semnat">
      <CardHead icon={ShieldCheck} title="Catalog oficial" aside={sig && <Badge tone={sig.verified ? "ok" : "error"}>{sig.verified ? `${sig.algorithm} valid` : "Semnătură invalidă"}</Badge>} />
      {!sig ? <p className="bt-sub">Nesemnat încă.</p> : (
        <>
          <ul className="mv-official">
            {report.catalog?.map((t, i) => <li key={t.track_id} style={{ "--row": i } as CSSProperties}><Icon as={BadgeCheck} />{t.title}{passports.some((p) => p.track_id === t.track_id && p.ok) && <span className="bt-pill">pașaport</span>}</li>)}
          </ul>
        </>
      )}
    </section>
  );
}

function Samples({ trackId, title, check, onReport }: { trackId: string | null; title?: string; check?: SampleCheck; onReport: (r: Protection) => void }) {
  const bad = unlicensed(check);
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const grant = async (refId: string, name: string, by: Signer) => {
    if (!trackId) return;
    setBusy(`${refId}:${by}`);
    try {
      onReport(await licenseSample(trackId, refId, by));
      toast({ title: "Sample licențiat", text: `${name} · semnat ML-DSA-65` });
    } catch (e) {
      toast({ tone: "error", title: "Licența nu s-a semnat", text: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };
  return (
    <section className="bt-card" style={place(12)} aria-label="Sample-uri înainte de lansare">
      <CardHead icon={AudioWaveform} title={`Sample-uri · ${title ?? "piesă"}`}
        aside={check && <Badge tone={bad.length ? "wait" : "neutral"} icon={bad.length ? FileWarning : undefined}>{bad.length ? `${bad.length} fără licență` : "Totul licențiat"}</Badge>} />
      {!check ? (
        <EmptyState icon={AudioWaveform} title="Încă neverificată" />
      ) : (
        <>
          <div className="mv-samplebar" role="img" aria-label="Unde apar fragmentele în piesă">
            {check.items.map((s) => (
              <span key={`${s.ref_id}-${s.start_sec}`} className={s.licensed ? "" : "is-risk"} title={s.title}
                style={{ left: `${(s.start_sec / check.duration_sec) * 100}%`, width: `${((s.end_sec - s.start_sec) / check.duration_sec) * 100}%`, "--at": s.start_sec / check.duration_sec } as CSSProperties} />
            ))}
            <b className="mv-samplebar__scan" /><i>0:00</i><i>{formatTime(check.duration_sec)}</i>
          </div>
          {check.items.length > 0 && (
            <div className="mv-tablewrap">
              <table className="mv-table">
                <thead><tr><th scope="col">Unde</th><th scope="col">Din piesa</th><th scope="col">Potrivire</th><th scope="col">Licență</th></tr></thead>
                <tbody>
                  {samplesByRisk(check.items).map((s) => (
                    <tr key={`${s.ref_id}-${s.start_sec}`}>
                      <td className="mv-mono">{formatTime(s.start_sec)}–{formatTime(s.end_sec)}</td>
                      <td><span className="mv-cell-title"><b>{s.title}</b><span>{s.artist}</span></span></td>
                      <td><span className="mv-score"><ProgressBar value={s.pct} label="Potrivire" /><span className="mv-mono">{Math.round(s.pct)} %</span></span></td>
                      <td>{s.licensed ? (
                        <span className="mv-licensed"><Badge tone={s.license?.verified ? "ok" : "neutral"} icon={BadgeCheck}>Licențiat</Badge>{s.license && <span className="mv-sub">{s.license.by} · ML-DSA-65</span>}</span>
                      ) : (
                        <span className="mv-license">
                          <Badge tone="wait">Fără licență</Badge>
                          <Button size="sm" icon={Signature} busy={busy === `${s.ref_id}:artist`} disabled={busy !== null} onClick={() => void grant(s.ref_id, s.title, "artist")}>Licențiază ca artist</Button>
                          <Button size="sm" icon={Signature} busy={busy === `${s.ref_id}:label`} disabled={busy !== null} onClick={() => void grant(s.ref_id, s.title, "label")}>Licențiază ca label</Button>
                        </span>
                      )}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

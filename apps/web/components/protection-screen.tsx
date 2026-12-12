"use client";

import { AudioWaveform, BadgeCheck, Bot, Download, ExternalLink, FileWarning, ShieldCheck, Signature } from "lucide-react";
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
import { Seal } from "@/components/ui/seal";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatCompact, formatNumber, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { CLONE_LABEL, clonedViews, evidence, licenseSample, loadProtection, unlicensed, type Clone, type Protection, type SampleCheck } from "@/lib/protection";

export function ProtectionScreen({ trackId }: { trackId: string | null }) {
  const router = useRouter();
  const tracks = useQuery("tracks", api.tracks);
  const { data, error, reload, set } = useQuery("protectie", loadProtection, 30_000);
  const [choice, setChoice] = useState<string | null>(null);
  const clones = data?.clones ?? [];
  const selected = clones.find((c) => c.youtube_id === choice) ?? clones[0];
  const current = trackId ?? Object.keys(data?.samples ?? {})[0] ?? tracks.data?.[0]?.track.id ?? null;
  const sure = clones.filter((c) => c.verdict === "clona");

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
          <div className="bt-col" style={place(8)}>
            <Hero className="bt-hero--radar" label="Clone AI pe scurt">
              <div>
                <p className="bt-hero__tag">{data.artist ?? "Artistul"}{data.demo && " · date demo"}</p>
                <h2 className="bt-hero__title"><Count value={sure.length} format={(n) => plural(n, "clonă AI", "clone AI")} /> ale vocii</h2>
                <p className="bt-sub"><Count value={clonedViews(clones)} format={formatCompact} /> vizualizări pe clone</p>
              </div>
              {data.signature && <Seal signature={data.signature.signature} size={176} />}
            </Hero>
            <section className="bt-card" aria-label="Clone AI găsite">
              <CardHead icon={Bot} title="Clone AI găsite" />
              {clones.length === 0 ? (
                <EmptyState icon={ShieldCheck} title="Nicio clonă găsită" />
              ) : (
                <div className="mv-tablewrap">
                  <table className="mv-table">
                    <thead><tr><th scope="col">Video</th><th scope="col">Verdict</th><th scope="col">Scor</th><th scope="col" className="mv-num">Vizualizări</th></tr></thead>
                    <tbody>
                      {clones.map((c) => (
                        <tr key={c.youtube_id} className={`is-clickable${c.youtube_id === selected?.youtube_id ? " is-selected" : ""}`} onClick={() => setChoice(c.youtube_id)}>
                          <td><button type="button" className="mv-cell-title mv-cellbtn" aria-pressed={c.youtube_id === selected?.youtube_id}><b>{c.title}</b><span>{c.channel}</span></button></td>
                          <td className="mv-nowrap"><Badge tone={c.verdict === "clona" ? "wait" : "neutral"}>{CLONE_LABEL[c.verdict]}</Badge></td>
                          <td><span className="mv-score"><ProgressBar value={c.score} label="Scor" /><span className="mv-mono">{c.score}</span></span></td>
                          <td className="mv-num">{formatNumber(c.views)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
          <div className="bt-col" style={place(4)}>
            {selected && <CloneDetail key={selected.youtube_id} clone={selected} report={data} />}
            <Catalog report={data} />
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

function CloneDetail({ clone, report }: { clone: Clone; report: Protection }) {
  return (
    <section className="bt-card mv-detail" aria-label="Clona selectată">
      <div>
        <h2 className="mv-h2">{clone.title}</h2>
        <p className="mv-sub">{clone.channel}</p>
      </div>
      <ul className="mv-reasons">{clone.reasons.map((r, i) => <li key={r} style={{ "--row": i } as CSSProperties}>{r}</li>)}</ul>
      <div className="mv-stack" style={{ gap: "var(--space-2)" }}>
        <Button variant="primary" block icon={Download} onClick={() => download(`dovada-${clone.youtube_id}.json`, evidence(report, clone))}>Descarcă dovada</Button>
        {/^https:\/\//.test(clone.url) && <a className="mv-btn mv-btn--ghost" href={clone.url} target="_blank" rel="noreferrer"><Icon as={ExternalLink} />Vezi pe YouTube</a>}
      </div>
    </section>
  );
}

function Catalog({ report }: { report: Protection }) {
  const sig = report.signature;
  const passports = report.passports ?? [];
  return (
    <section className="bt-card" aria-label="Catalogul semnat">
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
  const grant = async (refId: string, name: string, by: "artist" | "label") => {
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
                  {check.items.map((s) => (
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

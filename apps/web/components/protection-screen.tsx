"use client";

import { AudioWaveform, BadgeCheck, Bot, Download, ExternalLink, FileWarning, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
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
import { api } from "@/lib/api";
import { formatAgo, formatCompact, formatNumber, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { CLONE_LABEL, clonedViews, evidence, loadProtection, unlicensed, type Clone, type Protection, type SampleCheck } from "@/lib/protection";

export function ProtectionScreen({ trackId }: { trackId: string | null }) {
  const router = useRouter();
  const tracks = useQuery("tracks", api.tracks);
  const { data, error, reload } = useQuery("protectie", loadProtection, 30_000);
  const [choice, setChoice] = useState<string | null>(null);
  const clones = data?.clones ?? [];
  const selected = clones.find((c) => c.youtube_id === choice) ?? clones[0];
  const current = trackId ?? Object.keys(data?.samples ?? {})[0] ?? tracks.data?.[0]?.track.id ?? null;
  const sure = clones.filter((c) => c.verdict === "clona");

  return (
    <>
      <PageHead
        title="Protecție"
        lead="Clone AI care folosesc vocea artistului și fragmente din alte piese ascunse în masterul tău. Catalogul semnat ML-DSA-65 arată ce e oficial."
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
                <p className="bt-sub">Au strâns {plural(clonedViews(clones), "vizualizare", "vizualizări")} pe YouTube. Niciuna nu e în catalogul semnat{data.clones_at && `, verificat ${formatAgo(data.clones_at)}`}.</p>
              </div>
              {data.signature && <Seal signature={data.signature.signature} size={176} />}
            </Hero>
            <section className="bt-card" aria-label="Clone AI găsite">
              <CardHead icon={Bot} title="Clone AI găsite" aside={<span className="bt-pill">{plural(clones.length, "video", "videouri")}</span>} />
              {clones.length === 0 ? (
                <EmptyState icon={ShieldCheck} title="Nicio clonă găsită">Radarul n-a găsit piese care să folosească vocea artistului fără să fie în catalog.</EmptyState>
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
          <Samples trackId={current} title={tracks.data?.find((t) => t.track.id === current)?.track.title} check={current ? data.samples[current] : undefined} />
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
        <p className="mv-sub">{clone.channel} · {formatCompact(clone.views)} vizualizări</p>
      </div>
      <ul className="mv-reasons">{clone.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      <p className="mv-sub">Dovada pune videoul lângă catalogul oficial, semnat de label. Platforma o poate verifica fără să ne creadă pe cuvânt.</p>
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
      <CardHead icon={ShieldCheck} title="Catalogul semnat" aside={sig && <Badge tone={sig.verified ? "ok" : "error"}>{sig.verified ? "Semnătură validă" : "Semnătură invalidă"}</Badge>} />
      {!sig ? <p className="bt-sub">Catalogul nu e semnat încă. Rulează verificarea radarului cu cheia label-ului.</p> : (
        <>
          <p className="bt-sub">{plural(report.catalog?.length ?? 0, "piesă oficială", "piese oficiale")}, semnate {sig.algorithm} cu cheia <span className="mv-mono">{sig.key_id}</span>.</p>
          <ul className="mv-official">
            {report.catalog?.map((t) => <li key={t.track_id}><Icon as={BadgeCheck} />{t.title}{passports.some((p) => p.track_id === t.track_id && p.ok) && <span className="bt-pill">pașaport</span>}</li>)}
          </ul>
        </>
      )}
    </section>
  );
}

function Samples({ trackId, title, check }: { trackId: string | null; title?: string; check?: SampleCheck }) {
  const bad = unlicensed(check);
  return (
    <section className="bt-card" style={place(12)} aria-label="Sample-uri înainte de lansare">
      <CardHead icon={AudioWaveform} title={`Sample-uri în ${title ?? "piesă"}`}
        aside={check && <Badge tone={bad.length ? "wait" : "neutral"} icon={bad.length ? FileWarning : undefined}>{bad.length ? `${plural(bad.length, "fragment", "fragmente")} fără licență` : "Nimic fără licență"}</Badge>} />
      {!check ? (
        <EmptyState icon={AudioWaveform} title="Piesa nu a fost verificată">
          Rulează <code className="mv-mono">python -m multivers_radar.protectie piesa {trackId ?? "trk_…"} master.wav</code> înainte de lansare.
        </EmptyState>
      ) : (
        <>
          <p className="bt-sub">Amprenta Chromaprint a masterului, comparată cu {plural(check.library_size, "piesă de referință", "piese de referință")}, verificat {formatAgo(check.checked_at)}.{bad.length > 0 && " Rezolvă licențele înainte de lansare."}</p>
          <div className="mv-samplebar" role="img" aria-label="Unde apar fragmentele în piesă">
            {check.items.map((s) => (
              <span key={`${s.ref_id}-${s.start_sec}`} className={s.licensed ? "" : "is-risk"} title={`${s.title} · ${formatTime(s.start_sec)}–${formatTime(s.end_sec)}`}
                style={{ left: `${(s.start_sec / check.duration_sec) * 100}%`, width: `${((s.end_sec - s.start_sec) / check.duration_sec) * 100}%` }} />
            ))}
            <i>0:00</i><i>{formatTime(check.duration_sec)}</i>
          </div>
          {check.items.length > 0 && (
            <div className="mv-tablewrap">
              <table className="mv-table">
                <thead><tr><th scope="col">În piesa ta</th><th scope="col">Din piesa</th><th scope="col">În original</th><th scope="col">Potrivire</th><th scope="col">Licență</th></tr></thead>
                <tbody>
                  {check.items.map((s) => (
                    <tr key={`${s.ref_id}-${s.start_sec}`}>
                      <td className="mv-mono">{formatTime(s.start_sec)}–{formatTime(s.end_sec)}</td>
                      <td><span className="mv-cell-title"><b>{s.title}</b><span>{s.artist}</span></span></td>
                      <td className="mv-mono">de la {formatTime(s.ref_start_sec)}</td>
                      <td><span className="mv-score"><ProgressBar value={s.pct} label="Potrivire" /><span className="mv-mono">{Math.round(s.pct)} %</span></span></td>
                      <td>{s.licensed ? <Badge icon={BadgeCheck}>Licențiat</Badge> : <Badge tone="wait">Fără licență</Badge>}</td>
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

"use client";

import { Check, ChevronDown, Download, ListChecks, PackageCheck, Save, ShieldCheck } from "lucide-react";
import { useRef, useState, type FocusEvent, type FormEvent } from "react";
import { StageBadge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead } from "@/components/ui/card";
import { SelectField, TextField } from "@/components/ui/field";
import { Icon, VARIANT_ICON } from "@/components/ui/icon";
import { JobProgress } from "@/components/ui/job-progress";
import { Seal } from "@/components/ui/seal";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api, fileUrl, USES_MOCKS } from "@/lib/api";
import { plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { normalizeIsrc } from "@/lib/upload";
import type { Clip, Release } from "@/lib/types";
import { stageOf, unseenClips, VARIANT_LABEL } from "@/lib/variants";
import { ApprovalButton } from "./approval-button";
import { useTrack } from "./track-context";
import { TrackHeader } from "./track-header";

/** Ce se poate modifica, cu formele din Release (toate câmpurile lor sunt în ReleaseUpdate). */
type ReleasePatch = Partial<Pick<Release, "items" | "release_date" | "release_time" | "distributor">>;

export function ReleaseScreen() {
  const { track, variants, jobs, clips, refresh } = useTrack();
  const running = jobs.filter((j) => j.kind === "release_export" && (j.status === "queued" || j.status === "running"));
  const { data: release, error, reload, set } = useQuery(`release:${track.id}`, () => api.release(track.id), running.length > 0 ? 1500 : 6000);
  const [busy, setBusy] = useState(false);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const pending = useRef(0);
  const toast = useToast();

  if (!release) return <><TrackHeader />{error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Skeleton rows={4} />}</>;

  const update = async (patch: ReleasePatch) => {
    // Arătăm schimbarea imediat: două comutări rapide pleacă amândouă de la starea nouă.
    set({ ...release, ...patch });
    pending.current++;
    // Una după alta: pornite odată, s-ar putea aplica pe dos. Ecranul ia starea serverului după ultima.
    const saved = queue.current.then(() => api.updateRelease(track.id, patch));
    queue.current = saved.catch(() => undefined);
    try {
      const next = await saved;
      if (--pending.current === 0) set(next);
    } catch (e) {
      pending.current--;
      toast({ tone: "error", title: "Pachetul nu s-a salvat", text: (e as Error).message });
      void reload();
    }
  };
  const exportPackage = async () => {
    setBusy(true);
    try {
      await api.exportRelease(track.id);
      // Semnătura e alta la fiecare export: fără reload, linkul ar mai duce câteva secunde la arhiva veche.
      await Promise.all([refresh(), reload()]);
    } catch (e) {
      toast({ tone: "error", title: "Pachetul nu s-a exportat", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };

  // Variantele respinse nu ajung aici: API-ul le lasă în afara pachetului.
  const waiting = release.items.filter((i) => i.approval !== "approved").length;
  // Un clip editat după aprobare ține și el exportul pe loc, până îl vede artistul.
  const unseen = waiting === 0 ? unseenClips(variants, clips).length : 0;
  const exportable = release.items.length > 0 && waiting === 0 && unseen === 0;
  // API-ul trece `package_key` când pornește exportul, deci un export eșuat nu înseamnă pachet gata. Job-urile vin de la cel mai nou.
  const lastExport = jobs.find((j) => j.kind === "release_export");
  const failed = lastExport?.status === "failed";
  const packaged = release.package_key !== null && running.length === 0 && !failed && unseen === 0;

  return (
    <>
      <TrackHeader
        actions={
          <>
            {packaged && !USES_MOCKS && <a className="mv-btn mv-btn--secondary" href={fileUrl.release(track.id, release.manifest_signature?.slice(0, 16))} download><Icon as={Download} />Descarcă arhiva</a>}
            {unseen > 0 || (waiting > 0 && release.items.length > 0) ? <ApprovalButton /> : <Button variant="primary" icon={PackageCheck} busy={busy || running.length > 0} disabled={!exportable} onClick={() => void exportPackage()}>Exportă pachetul</Button>}
          </>
        }
      />
      {release.items.length === 0 && !track.isrc ? (
        <IsrcForm trackId={track.id} onSaved={async () => void (await Promise.all([refresh(), reload()]))} />
      ) : release.items.length === 0 && variants.some((v) => stageOf(v) === "rejected") ? (
        <EmptyState icon={PackageCheck} title="Artistul a respins toate variantele" action={<ButtonLink href={`/piese/${track.id}/variante`}>Deschide variantele</ButtonLink>}>
          Schimbă reglajele, randează din nou și cere iar aprobarea.
        </EmptyState>
      ) : release.items.length === 0 ? (
        <EmptyState icon={PackageCheck} title="Nimic de lansat deocamdată" action={<ButtonLink href={`/piese/${track.id}/variante`}>Deschide variantele</ButtonLink>}>
          Pachetul se completează singur cu variantele gata, care au ISRC.
        </EmptyState>
      ) : (
        <div className="mv-split mv-split--release">
          <div className="bt-col">
            <section className="bt-card" aria-label="Pachetul pentru distribuitor">
            <CardHead icon={PackageCheck} title="Pachetul pentru distribuitor" aside={<span className="bt-pill">{plural(release.items.length, "variantă", "variante")}</span>} />
            <div className="mv-tablewrap">
              <table className="mv-table">
                <thead>
                  <tr><th scope="col">Titlu la distribuitor</th><th scope="col">ISRC</th><th scope="col">Canvas</th><th scope="col">Content ID</th><th scope="col">Aprobare</th></tr>
                </thead>
                <tbody>
                  {release.items.map((item) => (
                    <ReleaseRow
                      key={item.variant_id} item={item} clips={clips}
                      onChange={(next) => void update({ items: release.items.map((i) => (i.variant_id === next.variant_id ? next : i)) })}
                    />
                  ))}
                </tbody>
              </table>
            </div>
            </section>
            <JobProgress title="Pregătim pachetul" jobs={running} nameOf={() => "Arhiva pentru distribuitor"} />
            {failed && <ErrorState title="Pachetul nu s-a făcut" message={lastExport.error ?? "Exportă-l din nou."} />}
            {packaged && (
              <section className="bt-card bt-sealed" aria-label="Pachetul e gata">
                {release.manifest_signature && <Seal signature={release.manifest_signature} size={132} />}
                <div>
                  <CardHead icon={ShieldCheck} title="Pachetul e gata" />
                  <p className="mv-sub">{USES_MOCKS ? "Pe datele de test, semnătura e demo și nu există arhivă de descărcat." : "Manifestul e semnat cu ML-DSA-65. Sigiliul e desenat din semnătură: dacă se schimbă ceva în pachet, se schimbă și el."}</p>
                  {release.manifest_signature && <p className="mv-code">{release.manifest_signature.slice(0, 60)}…</p>}
                </div>
              </section>
            )}
          </div>
          <aside className="bt-card">
            <CardHead icon={ListChecks} title="De verificat" aside={<span className="bt-pill">{release.checklist.filter((c) => c.done).length} / {release.checklist.length}</span>} />
            <ul className="mv-checklist">
              {release.checklist.map((c) => (
                <li key={c.key}>
                  {c.done ? <span className="mv-ok"><Icon as={Check} /></span> : <span className="mv-todo" />}
                  <span>{c.label}<span className="mv-hidden">{c.done ? ", gata" : ", de făcut"}</span>{noteOf(c.detail) && <small>{noteOf(c.detail)}</small>}</span>
                  <span>{c.detail?.split(" · ")[0]}</span>
                </li>
              ))}
            </ul>
            <ReleaseDetails release={release} onSave={(patch) => void update(patch)} />
            {unseen > 0 && <p className="mv-sub">{unseen === 1 ? "Un clip s-a schimbat după aprobare, iar artistul nu l-a văzut." : `${plural(unseen, "clip", "clipuri")} s-au schimbat după aprobare, iar artistul nu le-a văzut.`} Cere iar aprobarea, apoi poți exporta.</p>}
            {waiting > 0 && (
              <p className="mv-sub">Exportul se deschide după ce artistul aprobă {waiting === 1 ? "varianta rămasă" : `încă ${plural(waiting, "variantă", "variante")}`}.</p>
            )}
          </aside>
        </div>
      )}
    </>
  );
}

/** Fără ISRC, variantele nu pot primi coduri. Îl adaugi aici, fără să încarci din nou piesa. */
function IsrcForm({ trackId, onSaved }: { trackId: string; onSaved: () => Promise<void> }) {
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const code = normalizeIsrc(value);
  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (!code) return;
    setBusy(true);
    try {
      await api.updateTrack(trackId, { isrc: code });
      await onSaved();
    } catch (err) {
      toast({ tone: "error", title: "ISRC-ul nu s-a salvat", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="bt-card" style={{ maxWidth: 480 }} onSubmit={(e) => void save(e)}>
      <div>
        <h2 className="mv-h2">Piesa nu are ISRC</h2>
        <p className="mv-sub">Adaugă codul de la casa de discuri. Variantele primesc coduri în continuarea lui, apoi poți face pachetul.</p>
      </div>
      <TextField label="ISRC" mono placeholder="RO-A12-26-00417" value={value} error={value.trim() && !code ? "Forma corectă: RO-A12-26-00417." : null} onChange={(e) => setValue(e.target.value)} />
      <Button type="submit" icon={Save} busy={busy} disabled={!code}>Salvează ISRC-ul</Button>
    </form>
  );
}

/** „2 / 2 · 2 respinse, în afara pachetului”: ce urmează după cifră stă sub etichetă, altfel nu încape. */
const noteOf = (detail: string | null) => detail?.split(" · ").slice(1).join(" · ");

type Item = Release["items"][number];

function ReleaseRow({ item, clips, onChange }: { item: Item; clips: Clip[]; onChange: (item: Item) => void }) {
  const own = clips.filter((c) => c.variant_id === item.variant_id && (c.status === "ready" || c.id === item.canvas_clip_id));
  const name = VARIANT_LABEL[item.variant_type];
  return (
    <tr>
      <td>
        <div className="mv-celltrack">
          <span className="mv-thumb"><Icon as={VARIANT_ICON[item.variant_type]} /></span>
          <span className="mv-cell-title mv-cell-title--wrap"><b>{item.title_at_distributor}</b><span>{name}</span></span>
        </div>
      </td>
      <td className="mv-mono mv-nowrap">{item.isrc}</td>
      <td>
        <span className="mv-select mv-select--sm mv-canvas">
          <select aria-label={`Spotify Canvas pentru ${name}`} value={item.canvas_clip_id ?? ""} onChange={(e) => onChange({ ...item, canvas_clip_id: e.target.value || null })}>
            <option value="">Fără Canvas</option>
            {own.map((c, i) => <option key={c.id} value={c.id}>{own.length > 1 ? `Clipul ${i + 1}` : "Clipul variantei"}</option>)}
          </select>
          <Icon as={ChevronDown} />
        </span>
      </td>
      <td>
        <input
          type="checkbox" role="switch" className="mv-switch" aria-label={`Content ID pentru ${name}`} checked={item.content_id}
          onChange={(e) => onChange({ ...item, content_id: e.target.checked })}
        />
      </td>
      <td><StageBadge stage={item.approval} feminine /></td>
    </tr>
  );
}

const HOURS = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`);

/** Câmpurile se salvează când ieși din ele; ora, când o alegi. */
function ReleaseDetails({ release, onSave }: { release: Release; onSave: (patch: ReleasePatch) => void }) {
  const save = (key: "release_date" | "distributor") => (e: FocusEvent<HTMLInputElement>) => {
    const value = e.target.value.trim() || null;
    if (value !== release[key]) onSave({ [key]: value });
  };
  const time = release.release_time?.slice(0, 5) ?? "";
  return (
    <div className="mv-stack">
      <TextField label="Data lansării" key={`d${release.release_date}`} type="date" defaultValue={release.release_date ?? ""} onBlur={save("release_date")} />
      {/* Listă, nu câmp de oră: pe un Windows în engleză, browserul ar scrie „12:00 AM”. */}
      <SelectField label="Ora" value={time} onChange={(e) => onSave({ release_time: e.target.value || null })}>
        <option value="">Nestabilită</option>
        {(HOURS.includes(time) || !time ? HOURS : [...HOURS, time].sort()).map((h) => <option key={h} value={h}>{h}</option>)}
      </SelectField>
      <TextField label="Distribuitor" key={`n${release.distributor}`} defaultValue={release.distributor ?? ""} placeholder="Numele distribuitorului" onBlur={save("distributor")} />
    </div>
  );
}

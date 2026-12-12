"use client";

import { ChevronDown, Clapperboard, FileAudio, Layers, LockKeyhole, Radar, Route, Trash2, Upload, WandSparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { PageHead } from "@/components/shell/page-head";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead } from "@/components/ui/card";
import { SelectField, Switch, TextField } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { Icon, VARIANT_ICON } from "@/components/ui/icon";
import { Readout } from "@/components/ui/readout";
import { Sculpture } from "@/components/ui/sculpture";
import { useToast } from "@/components/ui/toast";
import { analyzeFile, type LocalAnalysis } from "@/lib/analyze";
import { api, USES_MOCKS } from "@/lib/api";
import { demoMaster, rememberUpload } from "@/lib/demo-audio";
import { formatBytes, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import type { Lang, VariantType } from "@/lib/types";
import { normalizeIsrc, titleFromFile } from "@/lib/upload";
import { GENERATED_TYPES, VARIANT_HINT, VARIANT_LABEL } from "@/lib/variants";
import { peaks, readAudioInfo, type AudioInfo } from "@/lib/wav";

const LANG_SETS: { value: string; label: string; langs: [Lang, ...Lang[]] }[] = [
  { value: "ro-en", label: "Română și engleză", langs: ["ro", "en"] },
  { value: "ro", label: "Doar română", langs: ["ro"] },
  { value: "all", label: "Română, engleză și spaniolă", langs: ["ro", "en", "es"] },
];

interface Master {
  file: File;
  info: AudioInfo;
  /** undefined cât timp se analizează, null dacă browserul nu poate decoda fișierul. */
  analysis?: LocalAnalysis | null;
}

export function UploadScreen() {
  const router = useRouter();
  const toast = useToast();
  const tracks = useQuery("tracks", api.tracks);
  const [master, setMaster] = useState<Master | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [preparing, setPreparing] = useState(false);
  const [title, setTitle] = useState("");
  const [artist, setArtist] = useState<string | null>(null);
  const [isrc, setIsrc] = useState("");
  const [released, setReleased] = useState("");
  const [types, setTypes] = useState<VariantType[]>(["sped_up", "slowed_reverb", "bass_boost", "karaoke"]);
  const [clips, setClips] = useState(true);
  const [langs, setLangs] = useState("ro-en");
  const [footage, setFootage] = useState<File[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  /** Piesa creată deja: dacă un pas de după cade, încercarea următoare nu o încarcă a doua oară. */
  const created = useRef<{ id: string; footageSent: boolean } | null>(null);

  /** Câte fișiere s-au ales până acum. */
  const picked = useRef(0);

  const artistName = artist ?? tracks.data?.[0]?.track.artist ?? "";
  const code = normalizeIsrc(isrc);
  const isrcError = isrc.trim() && !code ? "Forma corectă: RO-A12-26-00417." : null;
  // Fără variante bifate, piesa doar se adaugă: o vezi în Radar și în Mina de aur.
  const ready = master && title.trim() && artistName.trim() && !isrcError;
  const onlyTrack = types.length === 0;

  const choose = async (file: File) => {
    picked.current++;
    setProblem(null);
    const info = /\.(wav|flac)$/i.test(file.name) ? readAudioInfo(await file.slice(0, 65_536).arrayBuffer(), file.size) : null;
    if (!info) {
      setProblem("Masterul trebuie să fie WAV sau FLAC. Exportă-l așa și încearcă din nou.");
      return;
    }
    created.current = null;
    setMaster({ file, info });
    setTitle((t) => t || titleFromFile(file.name));
    const analysis = await analyzeFile(file).catch(() => null);
    setMaster((m) => (m?.file === file ? { ...m, analysis } : m));
  };

  const useDemo = async () => {
    setPreparing(true);
    const before = picked.current;
    try {
      const file = await demoMaster();
      // Cât se compunea demo-ul, ai ales fișierul tău.
      if (before === picked.current) await choose(file);
    } finally {
      setPreparing(false);
    }
  };

  const generate = async () => {
    if (!master) return;
    try {
      if (!created.current) {
        setBusy("Încărcăm masterul");
        const track = await api.uploadTrack(master.file, { title: title.trim(), artist: artistName.trim(), isrc: code, released_on: released || null });
        rememberUpload(track.id, master.file);
        created.current = { id: track.id, footageSent: false };
      }
      const { id } = created.current;
      if (footage.length > 0 && !created.current.footageSent) {
        setBusy("Încărcăm clipurile artistului");
        await api.uploadFootage(id, footage);
        created.current.footageSent = true;
      }
      if (onlyTrack) {
        setBusy("Pornim radarul");
        await api.scanRadar(id).catch((e: Error) => toast({ tone: "error", title: "Radarul nu a pornit", text: e.message }));
        router.push(`/radar?piesa=${id}`);
        return;
      }
      setBusy("Pornim generarea");
      await api.startVariants(id, {
        types: types as [VariantType, ...VariantType[]], generate_clips: clips, hook_langs: LANG_SETS.find((l) => l.value === langs)!.langs,
      });
      router.push(`/piese/${id}/variante`);
    } catch (e) {
      toast({ tone: "error", title: "Piesa nu a plecat", text: (e as Error).message });
      setBusy(null);
    }
  };

  const count = types.length;
  return (
    <form style={{ display: "contents" }} onSubmit={(e) => { e.preventDefault(); void generate(); }}>
      <PageHead title="Încarcă o piesă" lead="Trimite masterul. Detectăm tempo-ul, tonalitatea și durata, iar tu alegi ce variante oficiale generăm." />
      <div className="mv-upgrid">
        <div className="bt-col">
          <section className="bt-card" aria-label="Master">
            <CardHead icon={FileAudio} title="Masterul" aside={<span className="bt-pill">WAV sau FLAC</span>} />
            {master ? (
              <MasterCard master={master} disabled={busy !== null} onRemove={() => { setMaster(null); created.current = null; }} />
            ) : (
              <>
                <DropZone label="Trage masterul aici sau alege-l" hint="Rămâne pe serverul label-ului, criptat." accept=".wav,.flac" onFiles={(f) => void choose(f[0]!)} />
                {USES_MOCKS && <Button icon={FileAudio} busy={preparing} onClick={() => void useDemo()}>Folosește masterul demo</Button>}
              </>
            )}
            {problem && <p className="mv-help mv-help--error" role="alert">{problem}</p>}
            <div className="mv-metadist__body" style={{ padding: 0 }}>
              <TextField label="Titlu" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
              <TextField label="Artist" value={artistName} maxLength={200} onChange={(e) => setArtist(e.target.value)} />
              <TextField label="ISRC" mono placeholder="RO-A12-26-00417" value={isrc} error={isrcError} onChange={(e) => setIsrc(e.target.value)} />
              <p className="mv-sub">Variantele primesc coduri în continuarea lui. Fără ISRC, piesa nu poate merge la distribuitor.</p>
            </div>
            <details className="mv-metadist">
              <summary>Date pentru distribuitor<Readout small>opțional</Readout><span className="mv-chev" style={{ marginLeft: 0, display: "flex" }}><Icon as={ChevronDown} /></span></summary>
              <div className="mv-metadist__body">
                <TextField label="Data lansării" type="date" value={released} onChange={(e) => setReleased(e.target.value)} />
              </div>
            </details>
          </section>
        </div>
        <div className="bt-col">
          <section className="bt-card" aria-label="Variante">
            <CardHead icon={Layers} title="Variante de generat" aside={<span className="bt-pill">{plural(count, "aleasă", "alese")}</span>} />
            <div className="mv-picks">
              {GENERATED_TYPES.map((type) => (
                <label key={type} className="mv-pick">
                  <input type="checkbox" className="mv-box" checked={types.includes(type)} onChange={(e) => setTypes(e.target.checked ? [...types, type] : types.filter((t) => t !== type))} />
                  <Icon as={VARIANT_ICON[type]} />{VARIANT_LABEL[type]}<Readout small>{VARIANT_HINT[type]}</Readout>
                </label>
              ))}
              <label className="mv-pick" title="Mashup-ul se face din ecranul Mashup, după ce piesa e analizată.">
                <input type="checkbox" className="mv-box" disabled /><Icon as={VARIANT_ICON.mashup} />Mashup<Readout small>din Mashup</Readout>
              </label>
            </div>
          </section>
          <section className="bt-card" aria-label="Clipuri">
            <CardHead icon={Clapperboard} title="Clipuri 9:16" aside={<span className="bt-pill">Câte unul pe variantă</span>} />
            <Switch label="Generează clipuri pentru variante" checked={clips} onChange={setClips} />
            {clips && (
              <>
                <SelectField label="Limbile hook-urilor" value={langs} onChange={(e) => setLangs(e.target.value)}>
                  {LANG_SETS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
                </SelectField>
                <FootagePicker files={footage} onChange={(files) => { setFootage(files); if (created.current) created.current.footageSent = false; }} />
              </>
            )}
          </section>
        </div>
      </div>
      <Hero className="bt-hero--generate" label="Generează">
        <Sculpture trackId={master?.file.name ?? "trk_noapte"} />
        <div>
          <h2 className="bt-hero__title" role="status">{busy ?? (!master ? "Alege masterul" : onlyTrack ? "Doar piesa, fără variante" : `${plural(count, "variantă", "variante")}${clips ? ` și ${plural(count, "clip", "clipuri")}` : ""}`)}</h2>
          <p className="bt-hero__tag">{!master ? "Generarea durează câteva minute, în funcție de piesă." : onlyTrack ? "O adăugăm și pornim radarul pe YouTube. Variantele le poți genera mai târziu." : "Vezi progresul live pe pagina piesei."}</p>
        </div>
        <div className="mv-row">
          <Button type="submit" variant="primary" icon={onlyTrack ? Radar : WandSparkles} busy={busy !== null} disabled={!ready}>{onlyTrack ? "Adaugă piesa și scanează" : "Generează variantele"}</Button>
          <ButtonLink variant="ghost" href="/piese">Anulează încărcarea</ButtonLink>
        </div>
      </Hero>
      <section className="bt-card" aria-label="Ce urmează">
        <CardHead icon={Route} title="După ce apeși Generează" />
        <ol className="mv-pipe">
          <li>Separare piste (BS-RoFormer)</li><li>Variantele alese</li><li>Mastering la −14 LUFS</li><li>Clipuri UGC 9:16</li><li>Link de aprobare către artist</li>
        </ol>
        <p className="mv-secure"><Icon as={LockKeyhole} /><span><b>Masterul rămâne al tău.</b> E criptat cu ML-KEM-768 + X25519 înainte de salvare, iar fiecare aprobare e semnată cu ML-DSA-65.</span></p>
      </section>
    </form>
  );
}

function MasterCard({ master, disabled, onRemove }: { master: Master; disabled: boolean; onRemove: () => void }) {
  const { file, info, analysis } = master;
  const bars = analysis ? peaks(analysis.samples, 120) : null;
  return (
    <div className="mv-stack" style={{ gap: "var(--space-3)" }}>
      <div className="mv-master">
        <span className="mv-thumb" style={{ width: 52, height: 52 }}><Icon as={FileAudio} /></span>
        <div style={{ minWidth: 0 }}>
          <b style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{file.name}</b>
          <span className="mv-mono">{info.format} · {info.bits} biți · {(info.sampleRate / 1000).toLocaleString("ro-RO")} kHz · {formatBytes(file.size)}</span>
        </div>
        <Button variant="ghost" icon={Trash2} aria-label="Scoate masterul" disabled={disabled} onClick={onRemove} />
      </div>
      <div className="mv-miniwave" aria-hidden="true">{bars?.map((h, i) => <i key={i} style={{ height: `${Math.max(4, h * 92)}%` }} />)}</div>
      <div className="mv-detectrow" role="status">
        <span className="mv-muted">{analysis === undefined ? "Ascultăm piesa…" : "Estimat"}</span>
        <Readout small>{formatTime(info.durationSec)}</Readout>
        {analysis?.bpm && <Readout small led="on">{analysis.bpm} BPM</Readout>}
        {analysis?.key && <Readout small led="on">{analysis.key}</Readout>}
        {analysis === null && <span className="mv-muted">Tempo-ul și tonalitatea vin după încărcare.</span>}
      </div>
    </div>
  );
}

function DropZone({ label, hint, accept, onFiles }: { label: string; hint: string; accept: string; onFiles: (files: File[]) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  // Un fișier scăpat pe lângă zonă ar deschide fișierul în locul aplicației.
  useEffect(() => {
    const block = (e: globalThis.DragEvent) => e.preventDefault();
    window.addEventListener("dragover", block);
    window.addEventListener("drop", block);
    return () => {
      window.removeEventListener("dragover", block);
      window.removeEventListener("drop", block);
    };
  }, []);
  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const files = [...e.dataTransfer.files];
    if (files.length > 0) onFiles(files);
  };
  return (
    <>
      <button type="button" className={`mv-drop mv-drop--button${over ? " is-over" : ""}`} onClick={() => input.current?.click()} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
        <span className="mv-thumb"><Icon as={Upload} /></span><span><b>{label}</b><br />{hint}</span>
      </button>
      <input ref={input} type="file" accept={accept} hidden onChange={(e) => { const files = [...(e.target.files ?? [])]; e.target.value = ""; if (files.length > 0) onFiles(files); }} />
    </>
  );
}

function FootagePicker({ files, onChange }: { files: File[]; onChange: (files: File[]) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const add = (list: File[]) => {
    const good = list.filter((f) => /\.(mp4|mov)$/i.test(f.name));
    setProblem(good.length < list.length ? "Clipurile trebuie să fie MP4 sau MOV." : null);
    onChange([...files, ...good.filter((f) => !files.some((x) => x.name === f.name))]);
  };
  return (
    <div className="mv-field">
      <span className="mv-label">Clipurile artistului<span className="mv-value">opțional</span></span>
      <div className="mv-dropline" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); add([...e.dataTransfer.files]); }}>
        <span className="mv-thumb"><Icon as={Clapperboard} /></span>
        <div><b>{files.length > 0 ? plural(files.length, "clip ales", "clipuri alese") : "Filmări cu artistul"}</b>{files.length > 0 ? files.map((f) => f.name).join(", ") : "Fără ele, folosim imagini de stoc din Pexels"}</div>
        {files.length > 0 ? <Button size="sm" icon={Trash2} onClick={() => onChange([])}>Scoate clipurile</Button> : <Button size="sm" onClick={() => input.current?.click()}>Alege clipuri</Button>}
      </div>
      {problem && <span className="mv-help mv-help--error" role="alert">{problem}</span>}
      <input ref={input} type="file" accept="video/mp4,video/quicktime,.mp4,.mov" multiple hidden onChange={(e) => { add([...(e.target.files ?? [])]); e.target.value = ""; }} />
    </div>
  );
}

"use client";

import { FileSignature, KeyRound, LinkIcon, ListChecks, LockKeyhole, Plug, Server, ShieldCheck, Sparkles, Users, type LucideIcon } from "lucide-react";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { CardHead, place } from "@/components/ui/card";
import { Icon } from "@/components/ui/icon";
import { ErrorState, Skeleton } from "@/components/ui/state";
import { api, USES_MOCKS } from "@/lib/api";
import { initials } from "@/lib/format";
import { useQuery } from "@/lib/hooks";

/** Conexiunile vin din /health. Echipa și regulile sunt doar afișate: API-ul nu are încă endpoint-uri pentru setări. */
export function SettingsScreen() {
  const { data: health, error, reload } = useQuery("health", api.health, 10_000);
  const tracks = useQuery("tracks", api.tracks);
  const artist = tracks.data?.[0]?.track.artist;

  return (
    <>
      <PageHead title="Setări" lead="Cine are acces, ce e conectat și cum sunt protejate piesele." />
      <div className="bt-grid">
        <section className="bt-card" style={place(7, 2)} aria-label="Conexiuni">
          <CardHead icon={Plug} title="Conexiuni" aside={health && <span className="bt-pill">{USES_MOCKS ? "Date de test" : "Verificat acum"}</span>} />
          <p className="bt-sub">{USES_MOCKS ? "Aplicația rulează pe datele de test ale echipei. Serviciile de mai jos pornesc odată cu API-ul." : "Starea serviciilor, verificată la fiecare 10 secunde."}</p>
          {error && !health ? <ErrorState message={error} onRetry={() => void reload()} /> : !health ? <Skeleton rows={4} /> : (
            <div className="bt-links">
              <Connection icon={Server} name="API Multivers" text="Piese, variante, clipuri și aprobări" on={!USES_MOCKS && health.ok} />
              <Connection icon={ListChecks} name="Coada de lucru" text="Redis trimite job-urile la worker-ele audio, video și radar" on={health.redis} />
              <Connection icon={Sparkles} name="Claude" text="Scrie hook-urile și descrierile clipurilor" on={health.claude} />
              <Connection icon={FileSignature} name="Semnături ML-DSA" text="Semnează aprobările și manifestul lansării" on={health.semnaturi_ml_dsa} />
            </div>
          )}
        </section>
        <section className="bt-card" style={place(5)} aria-label="Echipă">
          <CardHead icon={Users} title="Echipă" />
          <div className="bt-event"><span className="bt-avatar" aria-hidden="true">ML</span><span><b>Manager label</b><small className="is-wrap">Încarcă piese, cere aprobări, exportă pachete</small></span><Badge>Label</Badge></div>
          {artist && <div className="bt-event"><span className="bt-avatar" aria-hidden="true">{initials(artist)}</span><span><b>{artist}</b><small className="is-wrap">Aprobă variantele de pe telefon, prin link, fără cont</small></span><Badge>Artist</Badge></div>}
        </section>
        <section className="bt-card" style={place(5)} aria-label="Securitate">
          <CardHead icon={ShieldCheck} title="Securitate" />
          <Rule icon={LockKeyhole} name="Masterele" text="Criptate cu ML-KEM-768 + X25519 înainte de salvare" />
          <Rule icon={KeyRound} name="Aprobările" text="Fiecare răspuns al artistului e semnat cu ML-DSA-65" />
          <Rule icon={LinkIcon} name="Linkurile de aprobare" text="Expiră după 7 zile și se folosesc o singură dată" />
        </section>
      </div>
    </>
  );
}

function Connection({ icon, name, text, on }: { icon: LucideIcon; name: string; text: string; on: boolean }) {
  return (
    <div className={`bt-link${on ? " is-on" : ""}`}>
      <span className="bt-chipicon"><Icon as={icon} /></span>
      <span className="bt-link__wire" aria-hidden="true" />
      <span className={`bt-st${on ? "" : " bt-st--wait"}`}><i />{on ? "Conectat" : "Neconectat"}</span>
      <div><b>{name}</b><p className="bt-sub">{text}</p></div>
    </div>
  );
}

function Rule({ icon, name, text }: { icon: LucideIcon; name: string; text: string }) {
  return <div className="bt-rule"><span className="bt-chipicon"><Icon as={icon} /></span><div><b>{name}</b><p className="bt-sub">{text}</p></div></div>;
}

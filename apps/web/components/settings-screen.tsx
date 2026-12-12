"use client";

import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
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
      <div className="mv-settings">
        <nav className="mv-subnav" aria-label="Secțiuni">
          <a className="mv-nav" href="#conexiuni">Conexiuni</a>
          <a className="mv-nav" href="#echipa">Echipă</a>
          <a className="mv-nav" href="#securitate">Securitate</a>
        </nav>
        <div className="mv-stack" style={{ gap: "var(--space-5)" }}>
          <section className="mv-panel" id="conexiuni">
            <h2 className="mv-h2">Conexiuni</h2>
            <p className="mv-sub">{USES_MOCKS ? "Aplicația rulează pe datele de test ale echipei. Serviciile de mai jos pornesc odată cu API-ul." : "Starea serviciilor, verificată la fiecare 10 secunde."}</p>
            {error && !health ? <ErrorState message={error} onRetry={() => void reload()} /> : !health ? <Skeleton rows={4} /> : (
              <>
                <Connection name="API Multivers" text="Piese, variante, clipuri și aprobări" on={!USES_MOCKS && health.ok} />
                <Connection name="Coada de lucru" text="Redis trimite job-urile la worker-ele audio, video și radar" on={health.redis} />
                <Connection name="Claude" text="Scrie hook-urile și descrierile clipurilor" on={health.claude} />
                <Connection name="Semnături ML-DSA" text="Semnează aprobările și manifestul lansării" on={health.semnaturi_ml_dsa} />
              </>
            )}
          </section>
          <section className="mv-panel" id="echipa">
            <h2 className="mv-h2">Echipă</h2>
            <div className="mv-people">
              <div className="mv-person"><span className="mv-avatar" aria-hidden="true">ML</span><div><b>Manager label</b><span>Încarcă piese, cere aprobări, exportă pachete</span></div><Badge>Label</Badge></div>
              {artist && <div className="mv-person"><span className="mv-avatar" aria-hidden="true">{initials(artist)}</span><div><b>{artist}</b><span>Aprobă variantele de pe telefon, prin link, fără cont</span></div><Badge>Artist</Badge></div>}
            </div>
          </section>
          <section className="mv-panel" id="securitate">
            <h2 className="mv-h2">Securitate</h2>
            <div className="mv-row-setting"><div><b>Masterele</b><span>Criptate cu ML-KEM-768 + X25519 înainte de salvare</span></div></div>
            <div className="mv-row-setting"><div><b>Aprobările</b><span>Fiecare răspuns al artistului e semnat cu ML-DSA-65</span></div></div>
            <div className="mv-row-setting"><div><b>Linkurile de aprobare</b><span>Expiră după 7 zile și se folosesc o singură dată</span></div></div>
          </section>
        </div>
      </div>
    </>
  );
}

function Connection({ name, text, on }: { name: string; text: string; on: boolean }) {
  return <div className="mv-row-setting"><div><b>{name}</b><span>{text}</span></div><Badge tone={on ? "neutral" : "wait"}>{on ? "Conectat" : "Neconectat"}</Badge></div>;
}

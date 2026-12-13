/** Datele de test ale echipei, din `packages/contracts/mocks`. Nimic inventat aici. */
import approval from "@contracts/mocks/approval.json";
import clips from "@contracts/mocks/clips_noapte.json";
import goldmine from "@contracts/mocks/goldmine.json";
import jobEvents from "@contracts/mocks/job_events.json";
import jobKaraoke from "@contracts/mocks/job_karaoke.json";
import mashupFits from "@contracts/mocks/mashup_fits.json";
import radar from "@contracts/mocks/radar.json";
import release from "@contracts/mocks/release_noapte.json";
import tracks from "@contracts/mocks/tracks.json";
import variants from "@contracts/mocks/variants_noapte.json";
import realApproval from "@contracts/mocks/hackstage/approval.json";
import realClips from "@contracts/mocks/hackstage/clips.json";
import realGoldmine from "@contracts/mocks/hackstage/goldmine.json";
import realFits from "@contracts/mocks/hackstage/mashup_fits.json";
import realRadar from "@contracts/mocks/hackstage/radar.json";
import realRelease from "@contracts/mocks/hackstage/release.json";
import realTracks from "@contracts/mocks/hackstage/tracks.json";
import realVariants from "@contracts/mocks/hackstage/variants.json";
import type { Approval, Clip, GoldmineItem, Job, JobEvent, MashupFit, RadarVideo, Release, TrackListItem, Variant } from "./types";

/**
 * `NEXT_PUBLIC_DEMO_DATA=hackstage`: prototipul public pornește pe datele reale de pe laptopul de demo
 * (3 piese, 717 videouri găsite de radar), exportate din API la 13 dec. 2026. Fără fișiere audio sau video:
 * piesele artiștilor nu se publică, deci playerul folosește audio demo.
 */
export const SNAPSHOT = process.env.NEXT_PUBLIC_DEMO_DATA === "hackstage";
/** Momentul în care au fost luate datele. Serverul de test mută toate orele cu cât a trecut de atunci. */
export const MOCKS_TAKEN_AT = SNAPSHOT ? "2026-12-13T02:21:00Z" : "2026-12-12T14:20:00Z";

interface Mocks {
  tracks: TrackListItem[];
  variants: Variant[];
  clips: Clip[];
  radar: RadarVideo[];
  goldmine: GoldmineItem[];
  approval: Approval;
  release: Release;
  mashupFits: MashupFit[];
  jobKaraoke: Job;
  jobEvents: JobEvent[];
}

/** O copie nouă de fiecare dată: serverul de test modifică datele. */
export function loadMocks(): Mocks {
  // TypeScript citește textele din JSON ca `string`; formele sunt verificate de testele din packages/contracts.
  const data = SNAPSHOT
    ? { tracks: realTracks, variants: realVariants, clips: realClips, radar: realRadar, goldmine: realGoldmine, approval: realApproval, release: realRelease, mashupFits: realFits, jobKaraoke, jobEvents }
    : { tracks, variants, clips, radar, goldmine, approval, release, mashupFits, jobKaraoke, jobEvents };
  return structuredClone(data) as unknown as Mocks;
}

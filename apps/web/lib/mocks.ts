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
import type { Approval, Clip, GoldmineItem, Job, JobEvent, MashupFit, RadarVideo, Release, TrackListItem, Variant } from "./types";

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
  return structuredClone({ tracks, variants, clips, radar, goldmine, approval, release, mashupFits, jobKaraoke, jobEvents }) as unknown as Mocks;
}

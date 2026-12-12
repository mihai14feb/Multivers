import type { Metadata } from "next";
import { RadarScreen } from "@/components/radar-screen";

export const metadata: Metadata = { title: "Radar" };

export default async function Page({ searchParams }: { searchParams: Promise<{ piesa?: string | string[] }> }) {
  const { piesa } = await searchParams;
  const trackId = typeof piesa === "string" ? piesa : null;
  // Altă piesă, alt ecran: filtrele și videoul ales nu trec de la o piesă la alta.
  return <RadarScreen key={trackId} trackId={trackId} />;
}

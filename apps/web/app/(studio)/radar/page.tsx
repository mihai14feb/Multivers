import type { Metadata } from "next";
import { RadarScreen } from "@/components/radar-screen";

export const metadata: Metadata = { title: "Radar" };

export default async function Page({ searchParams }: { searchParams: Promise<{ piesa?: string | string[] }> }) {
  const { piesa } = await searchParams;
  return <RadarScreen trackId={typeof piesa === "string" ? piesa : null} />;
}

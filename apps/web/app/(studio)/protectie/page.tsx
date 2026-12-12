import type { Metadata } from "next";
import { ProtectionScreen } from "@/components/protection-screen";

export const metadata: Metadata = { title: "Protecție" };

export default async function Page({ searchParams }: { searchParams: Promise<{ piesa?: string | string[] }> }) {
  const { piesa } = await searchParams;
  return <ProtectionScreen trackId={typeof piesa === "string" ? piesa : null} />;
}

import type { Metadata } from "next";
import { ApprovalScreen } from "@/components/approval-screen";

// Linkul e privat: nu intră în motoarele de căutare și nu pleacă mai departe prin Referer.
export const metadata: Metadata = { title: "Aprobă variantele", robots: { index: false, follow: false }, referrer: "no-referrer" };

export default async function Page({ params }: { params: Promise<{ token: string }> }) {
  return <ApprovalScreen token={(await params).token} />;
}

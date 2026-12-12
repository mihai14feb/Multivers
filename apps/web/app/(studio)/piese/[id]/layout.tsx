import type { ReactNode } from "react";
import { ApprovalDialog } from "@/components/track/approval-dialog";
import { TrackProvider } from "@/components/track/track-context";

export default async function TrackLayout({ params, children }: { params: Promise<{ id: string }>; children: ReactNode }) {
  const { id } = await params;
  return <TrackProvider key={id} id={id}>{children}<ApprovalDialog /></TrackProvider>;
}

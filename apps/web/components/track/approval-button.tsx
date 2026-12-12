"use client";

import { Send } from "lucide-react";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { useTrack } from "./track-context";

/** Acțiunea principală a piesei, până e totul aprobat. Contractul lasă aprobarea doar artistului, prin link semnat. */
export function ApprovalButton() {
  const { track, variants, releasable, requestApproval } = useTrack();
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  if (releasable) return <ButtonLink variant="primary" icon={Send} href={`/piese/${track.id}/lansare`}>Pregătește lansarea</ButtonLink>;

  const ask = async () => {
    setBusy(true);
    try {
      await requestApproval();
    } catch (e) {
      toast({ tone: "error", title: "Linkul nu s-a creat", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return <Button variant="primary" icon={Send} busy={busy} disabled={!variants.some((v) => v.status === "ready")} onClick={() => void ask()}>Cere aprobarea</Button>;
}

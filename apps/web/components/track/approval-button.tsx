"use client";

import { Send } from "lucide-react";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import type { Approval } from "@/lib/types";
import { ApprovalDialog } from "./approval-dialog";
import { useTrack } from "./track-context";

/** Acțiunea principală pe Variante și Clipuri. Contractul lasă aprobarea doar artistului, prin link semnat. */
export function ApprovalButton() {
  const { track, variants, allApproved, requestApproval } = useTrack();
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<Approval | null>(null);
  const toast = useToast();
  if (allApproved) return <ButtonLink variant="primary" icon={Send} href={`/piese/${track.id}/lansare`}>Pregătește lansarea</ButtonLink>;

  const ask = async () => {
    setBusy(true);
    try {
      setSent(await requestApproval());
    } catch (e) {
      toast({ tone: "error", title: "Linkul nu s-a creat", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const ready = variants.some((v) => v.status === "ready");
  return (
    <>
      <Button variant="primary" icon={Send} busy={busy} disabled={!ready} onClick={() => void ask()}>Cere aprobarea</Button>
      {sent && <ApprovalDialog approval={sent} onClose={() => setSent(null)} />}
    </>
  );
}

import type { ReactNode } from "react";
import { StudioShell } from "@/components/shell/studio-shell";

export default function StudioLayout({ children }: { children: ReactNode }) {
  return <StudioShell>{children}</StudioShell>;
}

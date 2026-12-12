import type { ReactNode } from "react";
import { Sidebar } from "@/components/shell/sidebar";

export default function StudioLayout({ children }: { children: ReactNode }) {
  return (
    <div className="mv-shell">
      <Sidebar />
      <main className="mv-main">
        <div className="mv-ambient" aria-hidden="true" />
        {children}
      </main>
    </div>
  );
}

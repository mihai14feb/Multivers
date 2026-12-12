import type { Metadata } from "next";
import { ReleaseScreen } from "@/components/track/release-screen";

export const metadata: Metadata = { title: "Lansare" };

export default function Page() {
  return <ReleaseScreen />;
}

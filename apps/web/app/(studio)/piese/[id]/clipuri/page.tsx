import type { Metadata } from "next";
import { ClipsScreen } from "@/components/track/clips-screen";

export const metadata: Metadata = { title: "Clipuri" };

export default function Page() {
  return <ClipsScreen />;
}

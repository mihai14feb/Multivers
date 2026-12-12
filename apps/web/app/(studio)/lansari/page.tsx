import type { Metadata } from "next";
import { ReleasesScreen } from "@/components/releases-screen";

export const metadata: Metadata = { title: "Lansări" };

export default function Page() {
  return <ReleasesScreen />;
}

import type { Metadata } from "next";
import { MashupScreen } from "@/components/mashup-screen";

export const metadata: Metadata = { title: "Mashup" };

export default function Page() {
  return <MashupScreen />;
}

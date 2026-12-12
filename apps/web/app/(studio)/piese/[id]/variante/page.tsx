import type { Metadata } from "next";
import { VariantsScreen } from "@/components/track/variants-screen";

export const metadata: Metadata = { title: "Variante" };

export default function Page() {
  return <VariantsScreen />;
}

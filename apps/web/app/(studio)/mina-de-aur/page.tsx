import type { Metadata } from "next";
import { GoldmineScreen } from "@/components/goldmine-screen";

export const metadata: Metadata = { title: "Mina de aur" };

export default function Page() {
  return <GoldmineScreen />;
}

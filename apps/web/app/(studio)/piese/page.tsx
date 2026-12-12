import type { Metadata } from "next";
import { CatalogScreen } from "@/components/catalog-screen";

export const metadata: Metadata = { title: "Piese" };

export default function Page() {
  return <CatalogScreen />;
}

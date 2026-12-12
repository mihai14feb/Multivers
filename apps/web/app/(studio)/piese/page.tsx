import type { Metadata } from "next";
import { CatalogScreen } from "@/components/catalog-screen";

export const metadata: Metadata = { title: "Piese" };

/** `?arata=pending` deschide catalogul gata filtrat, din cardurile de pe Acasă. */
export default async function Page({ searchParams }: { searchParams: Promise<{ arata?: string }> }) {
  const { arata } = await searchParams;
  return <CatalogScreen key={arata} show={arata} />;
}

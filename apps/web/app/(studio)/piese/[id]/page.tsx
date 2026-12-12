import { redirect } from "next/navigation";

export default async function TrackPage({ params }: { params: Promise<{ id: string }> }) {
  redirect(`/piese/${encodeURIComponent((await params).id)}/variante`);
}

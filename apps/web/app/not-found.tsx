import { Disc } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/state";

export default function NotFound() {
  return (
    <main className="mv-main">
      <EmptyState icon={Disc} title="Pagina nu există" action={<ButtonLink href="/piese">Deschide catalogul</ButtonLink>}>Verifică adresa sau pornește din catalog.</EmptyState>
    </main>
  );
}

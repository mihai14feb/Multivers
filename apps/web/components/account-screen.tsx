"use client";

import { BadgeCheck, Camera, FileSignature, LogIn, LogOut, Music2, Save, Settings, Smartphone, UserRound } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { Avatar } from "@/components/shell/account-menu";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { EmptyState } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { saveAccount, signOut, useAccount, type Account } from "@/lib/account";
import { api } from "@/lib/api";
import { plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";

export function AccountScreen() {
  const tracks = useQuery("tracks", api.tracks);
  const account = useAccount(tracks.data?.[0]?.track.artist);
  return (
    <>
      <PageHead title="Contul artistului" lead="Profilul tău și identitatea cu care semnezi piesele." />
      {account ? <Profile key={account.name + account.photo} account={account} count={tracks.data?.length} /> : (
        <section className="bt-card"><EmptyState icon={UserRound} title="Nu ești autentificat" action={<ButtonLink href="/intra" variant="primary" icon={LogIn}>Intră în cont</ButtonLink>}>Intră ca să-ți vezi profilul.</EmptyState></section>
      )}
    </>
  );
}

function Profile({ account, count }: { account: Account; count: number | undefined }) {
  const router = useRouter();
  const toast = useToast();
  const health = useQuery("health", api.health, 10_000);
  const [draft, setDraft] = useState(account);
  const file = useRef<HTMLInputElement>(null);
  const field = (k: keyof Account) => ({ value: draft[k] ?? "", onChange: (e: { target: { value: string } }) => setDraft({ ...draft, [k]: e.target.value }) });
  const photo = (f: File | undefined) => {
    if (!f) return;
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      const s = Math.min(img.width, img.height);
      c.width = c.height = 160;
      c.getContext("2d")!.drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, 0, 0, 160, 160);
      setDraft((d) => ({ ...d, photo: c.toDataURL("image/jpeg", 0.85) }));
      URL.revokeObjectURL(img.src);
    };
    img.src = URL.createObjectURL(f);
  };
  const save = (e: FormEvent) => {
    e.preventDefault();
    const next = { ...draft, name: draft.name.trim() || account.name };
    saveAccount(next);
    toast({ title: "Profil salvat", text: next.name });
  };
  const signed = health.data?.semnaturi_ml_dsa ?? false;
  return (
    <div className="bt-grid">
      <form className="bt-card mv-profile" style={place(7)} onSubmit={save} aria-label="Profil">
        <CardHead icon={UserRound} title="Profil" />
        <div className="mv-profile__photo">
          <Avatar account={draft} size="lg" />
          <input ref={file} type="file" accept="image/*" hidden onChange={(e) => photo(e.target.files?.[0])} />
          <Button icon={Camera} onClick={() => file.current?.click()}>Schimbă poza</Button>
          {draft.photo && <Button variant="ghost" onClick={() => setDraft({ ...draft, photo: null })}>Scoate poza</Button>}
        </div>
        <div className="mv-profile__fields">
          <TextField label="Numele de artist" {...field("name")} />
          <TextField label="Canal YouTube" placeholder="@canalul-tau" {...field("channel")} />
          <TextField label="Email" type="email" {...field("email")} />
          <TextField label="Casa de discuri" placeholder="Independent" {...field("label")} />
        </div>
        <Button type="submit" variant="primary" icon={Save}>Salvează profilul</Button>
      </form>
      <section className="bt-card mv-ident" style={place(5)} aria-label="Identitate">
        <CardHead icon={BadgeCheck} title="Identitate" />
        <div className="mv-ident__who">
          <Avatar account={draft} size="lg" />
          <span><b>{draft.name || account.name}</b><small>{draft.channel || "Fără canal legat"}</small></span>
          <Badge>Artist</Badge>
        </div>
        <Row icon={Music2} name="Catalog" text={count === undefined ? "Se încarcă" : plural(count, "piesă", "piese")} />
        <Row icon={FileSignature} name="Pașaportul piesei" text="Semnat cu ML-DSA-65" on={signed} />
        <Row icon={Smartphone} name="Aprobări" text="De pe telefon, prin link" />
        <div className="mv-card__actions">
          <ButtonLink href="/setari" icon={Settings}>Deschide setările</ButtonLink>
          <Button variant="ghost" icon={LogOut} onClick={() => { signOut(); router.push("/intra"); }}>Ieși din cont</Button>
        </div>
      </section>
    </div>
  );
}

function Row({ icon, name, text, on }: { icon: typeof UserRound; name: string; text: string; on?: boolean }) {
  return (
    <div className="bt-rule">
      <span className="bt-chipicon"><Icon as={icon} /></span>
      <div><b>{name}</b><p className="bt-sub">{text}</p></div>
      {on !== undefined && <span className={`bt-st${on ? "" : " bt-st--wait"}`}><i />{on ? "Activ" : "Neconectat"}</span>}
    </div>
  );
}

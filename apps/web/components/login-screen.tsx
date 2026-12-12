"use client";

import { LogIn, UserRound } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Backdrop } from "@/components/shell/studio-shell";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { signIn } from "@/lib/account";

export function LoginScreen() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<{ email?: string; password?: string }>({});
  const enter = (mail: string) => {
    signIn(mail);
    router.push("/");
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email)) return setError({ email: "Scrie o adresă de email validă." });
    if (password.length < 4) return setError({ password: "Parola are cel puțin 4 caractere." });
    enter(email.trim());
  };
  return (
    <main className="mv-login">
      <Backdrop />
      <form className="bt-card mv-login__card" onSubmit={submit} noValidate>
        <div className="bt-brand"><span className="bt-logo" aria-hidden="true"><i /><i /><i /><i /></span><b>Multivers</b></div>
        <div>
          <h1 className="mv-login__title">Intră în cont</h1>
          <p className="bt-sub">Cont demo: totul rămâne pe acest calculator.</p>
        </div>
        <TextField label="Email" type="email" autoComplete="email" value={email} onChange={(e) => { setEmail(e.target.value); setError({}); }} error={error.email} />
        <TextField label="Parolă" type="password" autoComplete="current-password" value={password} onChange={(e) => { setPassword(e.target.value); setError({}); }} error={error.password} />
        <Button type="submit" variant="primary" block icon={LogIn}>Intră în cont</Button>
        <Button block icon={UserRound} onClick={() => enter("")}>Intră ca Artist Demo</Button>
      </form>
    </main>
  );
}

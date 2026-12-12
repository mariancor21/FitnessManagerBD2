import { useEffect, useState, type FormEvent } from "react";
import { api, session } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const titles: Record<string, string> = {
  "/confirmare/solicita": "Retrimite e-mailul de verificare",
  "/resetare/solicita": "Am uitat parola",
  "/confirmare": "Confirmă adresa de e-mail",
  "/resetare": "Alege o parolă nouă",
};
export function isEmailRoute(path: string) {
  return Object.prototype.hasOwnProperty.call(titles, path);
}
export function EmailAccess({ path, query }: { path: string; query: string }) {
  const requestOnly = path.endsWith("/solicita");
  const reset = path === "/resetare";
  const [token] = useState(() => new URLSearchParams(query).get("token") || "");
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (token) window.history.replaceState(null, "", "#" + path);
  }, [path, token]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const form = new URLSearchParams();
    data.forEach((value, key) => form.set(key, String(value)));
    if (!requestOnly) form.set("token", token);
    setBusy(true);
    setError("");
    try {
      await session();
      const result = await api(path, form);
      setSuccess(result.messages.map((m) => m.text).join(" "));
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return <main className="mx-auto max-w-md px-6 py-16">
    <h1 className="mb-6 text-3xl font-semibold">{titles[path]}</h1>
    {success ? <p role="status">{success}</p> : !requestOnly && !token ?
      <p role="alert">Link incomplet. <a className="underline" href={"#" + path + "/solicita"}>Solicită un mesaj nou</a>.</p> :
      <form className="space-y-5" onSubmit={submit}>
        {requestOnly ? <>
          <p>Introdu adresa de e-mail a contului.</p>
          <label className="block">E-mail<Input type="email" name="email" autoComplete="email" maxLength={100} required /></label>
        </> : <>
          <p>{reset ? "Folosește între 12 și 256 de caractere." : "Introdu parola contului pentru a confirma această adresă."}</p>
          <label className="block">{reset ? "Parolă nouă" : "Parola contului"}
            <Input type="password" name="password" autoComplete={reset ? "new-password" : "current-password"}
              minLength={reset ? 12 : 1} maxLength={256} required /></label>
          {reset && <label className="block">Confirmă parola nouă<Input type="password" name="password_confirm"
            autoComplete="new-password" minLength={12} maxLength={256} required /></label>}
        </>}
        {error && <p role="alert">{error}</p>}
        <Button type="submit" disabled={busy}>{busy ? "Se verifică…" : requestOnly ? "Trimite e-mailul" : reset ? "Salvează parola" : "Confirmă adresa"}</Button>
      </form>}
    <a className="mt-6 block underline" href="/interfata/">Înapoi la autentificare</a>
  </main>;
}

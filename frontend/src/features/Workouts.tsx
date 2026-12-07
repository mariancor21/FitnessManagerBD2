import { useRef, useState, type FormEvent } from "react";
import { ArrowDown, ArrowUp, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Feedback } from "@/components/dashboard/shared";
import { api, useApi } from "@/lib/api";

type Exercise = {
  nume: string;
  serii: number;
  repetari: number;
  greutate_kg: string | null;
  pauza_secunde: number | null;
};
type Plan = { id_plan: number; nume: string; descriere: string; exercises: Exercise[] };
type Summary = Omit<Plan, "exercises"> & { numar_exercitii: number };
type Draft = { [Field in keyof Exercise]: string } & { key: number };
type Props = { go: (path: string) => void; notify: (message: string) => void };
const base = "/planuri";

export function WorkoutPlans({ go }: Props) {
  const state = useApi<{ plans: Summary[] }>(base);
  return (
    <div className="space-y-5">
      <Button onClick={() => go(`${base}/nou`)}><Plus size={18} /> Plan nou</Button>
      <Feedback loading={state.loading} error={state.error} retry={state.reload} />
      {state.data?.plans.length === 0 && (
        <Card><p className="text-sm text-muted">Nu ai încă niciun plan de antrenament.</p></Card>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        {state.data?.plans.map((plan) => (
          <Card key={plan.id_plan} className="space-y-3">
            <h2 className="break-words text-xl font-semibold">{plan.nume}</h2>
            {plan.descriere && <p className="line-clamp-3 break-words text-sm text-muted">{plan.descriere}</p>}
            <p className="text-sm text-muted">Exerciții în plan: {plan.numar_exercitii}</p>
            <Button variant="outline" onClick={() => go(`${base}/${plan.id_plan}`)}>Deschide planul</Button>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function ExistingWorkoutPlan({ path, ...props }: Props & { path: string }) {
  const state = useApi<Plan>(path);
  return state.data
    ? <WorkoutEditor key={state.data.id_plan} plan={state.data} {...props} />
    : <Feedback loading={state.loading} error={state.error} retry={state.reload} />;
}

export function WorkoutEditor({ plan, go, notify }: Props & { plan?: Plan }) {
  const [drafts, setDrafts] = useState<Draft[]>(() => (plan?.exercises || []).map((exercise, key) => ({
    key,
    nume: exercise.nume,
    serii: String(exercise.serii),
    repetari: String(exercise.repetari),
    greutate_kg: exercise.greutate_kg ?? "",
    pauza_secunde: String(exercise.pauza_secunde ?? ""),
  })));
  const nextKey = useRef(drafts.length);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState(false);
  const path = plan ? `${base}/${plan.id_plan}` : base;

  async function submit(url: string, payload: URLSearchParams) {
    setBusy(true);
    setError("");
    try {
      const result = await api(url, payload);
      notify(result.messages.map(({ text }) => text).join(" "));
      go(base);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void submit(path, new URLSearchParams({
      nume: String(form.get("nume")),
      descriere: String(form.get("descriere")),
      exercitii: JSON.stringify(drafts.map(({ key, ...exercise }) => exercise)),
    }));
  }

  function move(index: number, offset: number) {
    setDrafts((current) => {
      const next = [...current];
      const target = index + offset;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }

  return (
    <div className="max-w-4xl space-y-5">
      <Button variant="outline" disabled={busy} onClick={() => go(base)}>Înapoi la planuri</Button>
      <form onSubmit={save} className="space-y-5">
        <fieldset disabled={busy} className="space-y-5">
          <Card className="space-y-4">
            <h2 className="text-xl font-semibold">{plan ? "Editează planul" : "Plan nou"}</h2>
            <label className="block space-y-2 text-sm">
              Nume plan
              <Input name="nume" defaultValue={plan?.nume} maxLength={100} required />
            </label>
            <label className="block space-y-2 text-sm">
              Descriere (opțional)
              <textarea name="descriere" defaultValue={plan?.descriere} maxLength={1000}
                className="min-h-24 w-full rounded-xl border border-border bg-background px-4 py-3 text-base focus-visible:outline focus-visible:outline-primary" />
            </label>
          </Card>
          {drafts.map((exercise, index) => (
            <Card key={exercise.key} className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold">Exercițiul {index + 1}</h3>
                <div className="flex gap-2">
                  <Button type="button" variant="outline" size="icon" disabled={index === 0}
                    aria-label={`Mută exercițiul ${index + 1} mai sus`} onClick={() => move(index, -1)}>
                    <ArrowUp size={18} />
                  </Button>
                  <Button type="button" variant="outline" size="icon" disabled={index === drafts.length - 1}
                    aria-label={`Mută exercițiul ${index + 1} mai jos`} onClick={() => move(index, 1)}>
                    <ArrowDown size={18} />
                  </Button>
                  <Button type="button" variant="outline" aria-label={`Elimină exercițiul ${index + 1}`}
                    onClick={() => setDrafts((current) => current.filter(({ key }) => key !== exercise.key))}>
                    Elimină
                  </Button>
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                {([
                  { name: "nume", label: "Nume exercițiu", maxLength: 100, required: true },
                  { name: "serii", label: "Serii", type: "number", min: 1, max: 100, required: true },
                  { name: "repetari", label: "Repetări pe serie", type: "number", min: 1, max: 1000, required: true },
                  { name: "greutate_kg", label: "Greutate (kg, opțional)", type: "number", min: 0, max: 9999.99, step: 0.01 },
                  { name: "pauza_secunde", label: "Pauză (secunde, opțional)", type: "number", min: 0, max: 3600 },
                ] as const).map(({ name, label, ...input }) => (
                  <label key={name} className={`block space-y-2 text-sm ${name === "nume" ? "sm:col-span-2" : ""}`}>
                    {label}
                    <Input {...input} value={exercise[name]} onChange={(event) => {
                      const value = event.target.value;
                      setDrafts((current) => current.map((item) =>
                        item.key === exercise.key ? { ...item, [name]: value } : item));
                    }} />
                  </label>
                ))}
              </div>
            </Card>
          ))}
          <Button type="button" variant="outline" disabled={drafts.length >= 40} onClick={() => {
            const key = nextKey.current++;
            setDrafts((current) => [...current, {
              key, nume: "", serii: "3", repetari: "10", greutate_kg: "", pauza_secunde: "",
            }]);
          }}><Plus size={18} /> Adaugă exercițiu</Button>
        </fieldset>
        {error && <p role="alert" className="text-sm">{error}</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={busy}>{busy ? "Se salvează…" : "Salvează planul"}</Button>
          {plan && !deleting && (
            <Button type="button" variant="outline" disabled={busy} onClick={() => setDeleting(true)}>Șterge planul</Button>
          )}
        </div>
      </form>
      {plan && deleting && (
        <Card className="space-y-3">
          <p>Ștergi planul „{plan.nume}” și exercițiile lui?</p>
          <div className="flex flex-wrap gap-3">
            <Button disabled={busy} onClick={() => submit(`${path}/stergere`, new URLSearchParams())}>Confirmă ștergerea</Button>
            <Button variant="outline" disabled={busy} onClick={() => setDeleting(false)}>Păstrează planul</Button>
          </div>
        </Card>
      )}
    </div>
  );
}

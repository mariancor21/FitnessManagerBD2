import { useState, type FormEvent } from "react";
import { ArrowLeft, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Feedback, Notice } from "@/components/dashboard/shared";
import {
  api,
  localDateTime,
  today,
  useApi,
  type Row,
  type User,
} from "@/lib/api";

type Field = {
  name: string;
  label: string;
  type?: string;
  required?: boolean;
  min?: string | number;
  max?: string | number;
  step?: string;
  maxLength?: number;
  options?: { value: string; label: string }[];
  multiple?: boolean;
  hint?: string;
};
type FormDataResponse = {
  values?: Row;
  member?: Row;
  account?: Row;
  members?: Row[];
  trainers?: Row[];
  profiles?: Row[];
  subscriptions?: Row[];
  available?: Row[];
  selected?: number[];
};
type FormDefinition = {
  title: string;
  back: string;
  fields: Field[];
  note?: string;
};
const options = (rows: Row[], key: string, label: (row: Row) => string) =>
  rows.map((row) => ({ value: String(row[key]), label: label(row) }));
const person = (row: Row) => `${row.nume} ${row.prenume}`;
const field = (
  name: string,
  label: string,
  type = "text",
  required = true,
): Field => ({ name, label, type, required });
function definition(
  path: string,
  user: User,
  data: FormDataResponse,
): FormDefinition {
  if (path === "/antrenori/specializari/nou")
    return {
      title: "Specializare nouă",
      back: "/antrenori",
      fields: [
        { ...field("denumire", "Denumire"), maxLength: 100 },
        field("descriere", "Descriere", "textarea", false),
      ],
    };
  if (path.includes("/specializari"))
    return {
      title: "Specializările antrenorului",
      back: user.rol === "ADMIN" ? "/antrenori" : "/dashboard",
      fields: [
        {
          name: "specializari",
          label: "Specializări",
          multiple: true,
          options: options(data.available || [], "id_specializare", (row) =>
            String(row.denumire),
          ),
        },
      ],
      note: "Selectează specializările din catalogul existent.",
    };
  if (path.startsWith("/membri/"))
    return {
      title: path.endsWith("/nou") ? "Adaugă membru" : "Editează membrul",
      back: "/membri",
      fields: [
        field("nume", "Nume"),
        field("prenume", "Prenume"),
        field("email", "Email", "email"),
        field("telefon", "Telefon", "tel", false),
        {
          ...field("data_nasterii", "Data nașterii", "date", false),
          max: today(),
        },
        { ...field("data_inscriere", "Data înscrierii", "date"), max: today() },
      ],
      note: "Profilul de membru nu creează automat un cont de autentificare. Creează-l separat din Conturi.",
    };
  if (path.startsWith("/antrenori/"))
    return {
      title: "Profil antrenor",
      back: "/antrenori",
      fields: [
        field("nume", "Nume"),
        field("prenume", "Prenume"),
        field("email", "Email", "email"),
        field("telefon", "Telefon", "tel", false),
        { ...field("data_angajare", "Data angajării", "date"), max: today() },
        {
          ...field("salariu", "Salariu RON", "number", false),
          min: 0,
          step: "0.01",
        },
      ],
    };
  if (path.startsWith("/abonamente/tipuri/"))
    return {
      title: "Tip de abonament",
      back: "/abonamente",
      fields: [
        { ...field("denumire", "Denumire"), maxLength: 50 },
        {
          ...field("durata_zile", "Durată în zile", "number"),
          min: 1,
          max: 3650,
        },
        { ...field("pret", "Preț RON", "number"), min: 0, step: "0.01" },
        field("descriere", "Descriere", "textarea", false),
      ],
      note: "Modificarea prețului din catalog nu modifică sumele plăților deja înregistrate.",
    };
  if (path.startsWith("/clase/"))
    return {
      title: "Clasă fitness",
      back: "/clase",
      fields: [
        { ...field("denumire", "Denumire"), maxLength: 100 },
        {
          name: "id_antrenor",
          label: "Antrenor",
          required: true,
          options: options(data.trainers || [], "id_antrenor", person),
        },
        field("data_ora_start", "Data și ora", "datetime-local"),
        {
          ...field("durata_minute", "Durată în minute", "number"),
          min: 1,
          max: 480,
        },
        { ...field("capacitate", "Capacitate", "number"), min: 1, max: 10000 },
        field("descriere", "Descriere", "textarea", false),
      ],
      note: "Orele sunt locale pentru sală. Antrenorul unei clase existente rămâne cel atribuit inițial. Clasele cu rezervări nu pot fi mutate la alt interval.",
    };
  if (path === "/programari/nou")
    return {
      title: "Programare personală",
      back: "/programari",
      fields: [
        ...(user.rol !== "MEMBRU"
          ? [
              {
                name: "id_membru",
                label: "Membru",
                required: true,
                options: options(data.members || [], "id_membru", person),
              },
            ]
          : []),
        ...(user.rol !== "ANTRENOR"
          ? [
              {
                name: "id_antrenor",
                label: "Antrenor",
                required: true,
                options: options(data.trainers || [], "id_antrenor", person),
              },
            ]
          : []),
        field("data_ora_start", "Data și ora", "datetime-local"),
        {
          ...field("durata_minute", "Durată în minute", "number"),
          min: 1,
          max: 480,
        },
        field("observatii", "Observații", "textarea", false),
      ],
      note: "Disponibilitatea membrului și a antrenorului este verificată înainte de salvare. Orele sunt locale pentru sală.",
    };
  if (path === "/plati/nou")
    return {
      title: "Înregistrează o plată",
      back: "/plati",
      fields: [
        {
          name: "id_abonament",
          label: "Abonament",
          required: true,
          options: options(
            data.subscriptions || [],
            "id_abonament",
            (row) => `#${row.id_abonament} · ${person(row)} · ${row.denumire}`,
          ),
        },
        {
          ...field("suma", "Suma încasată RON", "number"),
          min: "0.01",
          max: "99999999.99",
          step: "0.01",
        },
        {
          ...field("data_plata", "Data plății", "datetime-local"),
          max: localDateTime(),
        },
        {
          name: "metoda_plata",
          label: "Metodă de plată",
          required: true,
          options: ["CASH", "CARD", "TRANSFER"].map((value) => ({
            value,
            label: value,
          })),
        },
        {
          name: "status_plata",
          label: "Status",
          required: true,
          options: ["EFECTUATA", "IN_ASTEPTARE", "RESPINSA"].map((value) => ({
            value,
            label: value.replace(/_/g, " "),
          })),
        },
        {
          name: "confirm",
          label: "Confirm că înregistrez această plată în evidență.",
          type: "checkbox",
          required: true,
        },
      ],
      note: "Aceasta este evidența unei plăți, fără procesare bancară. Suma este salvată independent de prețul curent al catalogului. Plățile în așteptare sau respinse nu intră în încasări.",
    };
  const editing = path.endsWith("/editare");
  return {
    title: editing
      ? "Editează contul"
      : `Cont nou de ${path.endsWith("MEMBRU") ? "membru" : "antrenor"}`,
    back: "/conturi",
    fields: [
      field("username", "Nume de utilizator"),
      field("email", "Email", "email"),
      ...(editing
        ? (data.values?.asteapta_email ? [] : [{ name: "activ", label: "Cont activ", type: "checkbox" }])
        : [
            {
              name: "profile_id",
              label: "Profil existent",
              options: [
                { value: "", label: "Creează profil nou" },
                ...options(data.profiles || [], "id", person),
              ],
            },
            {
              ...field("password", "Parolă", "password"),
              hint: "Minimum 12, maximum 256 de caractere.",
              maxLength: 256,
            },
            field("password_confirm", "Confirmă parola", "password"),
            {
              ...field("nume", "Nume profil nou", "text", false),
              hint: "Obligatoriu doar dacă alegi „Creează profil nou”.",
            },
            field("prenume", "Prenume profil nou", "text", false),
            field("telefon", "Telefon profil nou", "tel", false),
          ]),
    ],
    note: editing
      ? (data.values?.asteapta_email ? "Membrul își activează contul prin linkul primit pe e-mail." : "Poți activa sau dezactiva contul.")
      : "Contul poate fi folosit imediat pentru autentificare. Dacă alegi un profil existent, câmpurile pentru profil nou nu sunt folosite.",
  };
}
export function EntityForm({
  path,
  user,
  go,
  notify,
}: {
  path: string;
  user: User;
  go: (path: string) => void;
  notify: (message: string) => void;
}) {
  const state = useApi<FormDataResponse>(path);
  if (!state.data)
    return (
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
    );
  return (
    <LoadedForm
      key={path}
      path={path}
      data={state.data}
      user={user}
      go={go}
      notify={notify}
    />
  );
}
function LoadedForm({
  path,
  data,
  user,
  go,
  notify,
}: {
  path: string;
  data: FormDataResponse;
  user: User;
  go: (path: string) => void;
  notify: (message: string) => void;
}) {
  const config = definition(path, user, data);
  const defaults = data.values || data.member || data.account || {};
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) =>
      payload.append(key, String(value)),
    );
    try {
      const result = await api(path, payload);
      notify(
        result.messages.map((item) => item.text).join(" ") ||
          "Modificările au fost salvate.",
      );
      go(config.back);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="max-w-3xl space-y-5">
      <Button variant="ghost" onClick={() => go(config.back)}>
        <ArrowLeft size={17} /> Înapoi
      </Button>
      <h2 className="text-2xl font-semibold">{config.title}</h2>
      {config.note && <Notice>{config.note}</Notice>}
      <Card>
        <form onSubmit={save} className="grid gap-5 sm:grid-cols-2">
          {config.fields.map((item) => (
            <div
              key={item.name}
              className={
                item.type === "textarea" ||
                item.type === "checkbox" ||
                item.multiple
                  ? "sm:col-span-2"
                  : ""
              }
            >
              {item.multiple ? (
                <fieldset>
                  <legend className="mb-3 text-sm font-medium">
                    {item.label}
                  </legend>
                  {item.options?.length ? (
                    item.options.map((option) => (
                      <label
                        key={option.value}
                        className="mb-2 flex min-h-11 items-center gap-3"
                      >
                        <input
                          type="checkbox"
                          name={item.name}
                          value={option.value}
                          defaultChecked={data.selected?.includes(
                            Number(option.value),
                          )}
                          disabled={user.rol !== "ADMIN"}
                          className="h-5 w-5 accent-primary"
                        />
                        {option.label}
                      </label>
                    ))
                  ) : (
                    <p className="text-sm text-muted">
                      Catalogul de specializări este gol.
                    </p>
                  )}
                </fieldset>
              ) : item.type === "checkbox" ? (
                <label className="flex min-h-11 items-center gap-3">
                  <input
                    type="checkbox"
                    name={item.name}
                    value="da"
                    defaultChecked={Boolean(defaults[item.name])}
                    required={item.required}
                    className="h-5 w-5 accent-primary"
                  />
                  {item.label}
                </label>
              ) : (
                <>
                  <label
                    htmlFor={item.name}
                    className="mb-2 block text-sm font-medium"
                  >
                    {item.label}
                    {item.required && " *"}
                  </label>
                  {item.options ? (
                    <select
                      id={item.name}
                      name={item.name}
                      required={item.required}
                      defaultValue={String(defaults[item.name] ?? "")}
                      className="form-select"
                    >
                      {item.required && <option value="">Alege…</option>}
                      {item.options.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  ) : item.type === "textarea" ? (
                    <textarea
                      id={item.name}
                      name={item.name}
                      defaultValue={String(defaults[item.name] ?? "")}
                      className="form-select min-h-28"
                      maxLength={10000}
                    />
                  ) : (
                    <Input
                      id={item.name}
                      name={item.name}
                      type={item.type}
                      required={item.required}
                      min={item.min}
                      max={item.max}
                      step={item.step}
                      maxLength={
                        item.maxLength ?? (item.type === "password" ? 256 : 100)
                      }
                      autoComplete={
                        item.type === "password" ? "new-password" : undefined
                      }
                      defaultValue={String(
                        defaults[item.name] ??
                          (["data_inscriere", "data_angajare"].includes(
                            item.name,
                          )
                            ? today()
                            : item.name === "data_plata"
                              ? localDateTime()
                              : item.name === "durata_minute"
                                ? 60
                                : ""),
                      )}
                    />
                  )}
                </>
              )}
              {item.hint && (
                <p className="mt-2 text-xs text-muted">{item.hint}</p>
              )}
            </div>
          ))}
          {error && (
            <p
              role="alert"
              className="rounded-xl border border-red-400/40 p-4 text-sm sm:col-span-2"
            >
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3 sm:col-span-2">
            <Button
              disabled={
                saving ||
                (path.includes("/specializari") && user.rol !== "ADMIN")
              }
              type="submit"
            >
              <Save size={17} />
              {saving ? "Se salvează…" : "Salvează"}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={saving}
              onClick={() => go(config.back)}
            >
              Renunță
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}

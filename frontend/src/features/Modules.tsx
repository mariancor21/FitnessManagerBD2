import { Profile } from "./Gym";
import { useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Plus,
  Search,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Feedback,
  Notice,
  Section,
  Table,
  type Column,
} from "@/components/dashboard/shared";
import {
  api,
  dateLabel,
  money,
  today,
  useApi,
  type Row,
  type User,
} from "@/lib/api";

type Props = {
  user: User;
  go: (path: string) => void;
  notify: (message: string) => void;
};
type Lists = { [key: string]: Row[] };
const nameColumns: Column[] = [
  { key: "nume", label: "Nume" },
  { key: "prenume", label: "Prenume" },
];
const timeColumn: Column = {
  key: "data_ora_start",
  label: "Data și ora",
  format: "date",
};
export const paymentColumns: Column[] = [
  ...nameColumns,
  { key: "denumire", label: "Abonament" },
  { key: "suma", label: "Sumă", format: "money" },
  { key: "data_plata", label: "Data plății", format: "date" },
  { key: "metoda_plata", label: "Metodă" },
  { key: "status_plata", label: "Status", format: "status" },
];
const subscriptionColumns: Column[] = [
  ...nameColumns,
  { key: "denumire", label: "Abonament" },
  { key: "data_start", label: "Început", format: "date" },
  { key: "data_sfarsit", label: "Expirare", format: "date" },
  { key: "status_afisat", label: "Status", format: "status" },
];
function Add({ onClick, children }: { onClick: () => void; children: string }) {
  return (
    <Button onClick={onClick}>
      <Plus size={17} />
      {children}
    </Button>
  );
}
function useCommand(reload: () => void, notify: Props["notify"]) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(path: string, fields: Record<string, string> = {}) {
    setBusy(true);
    setError("");
    try {
      const result = await api(path, new URLSearchParams(fields));
      notify(
        result.messages.map((item) => item.text).join(" ") ||
          "Operația a fost efectuată.",
      );
      reload();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}
export function Members({ go, query }: Props & { query: string }) {
  const params = new URLSearchParams(query);
  const [search, setSearch] = useState(params.get("q") || "");
  const [filter, setFilter] = useState(params.get("status") || "toti");
  const { data, loading, error, reload } = useApi<{
    members: Row[];
    page: number;
    total: number;
  }>(`/membri?${params}`);
  function apply(event: FormEvent) {
    event.preventDefault();
    go(`/membri?q=${encodeURIComponent(search)}&status=${filter}`);
  }
  function paginate(page: number) {
    params.set("pagina", String(page));
    go(`/membri?${params}`);
  }
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-between gap-4">
        <form onSubmit={apply} className="flex flex-wrap items-end gap-3">
          <div>
            <label
              htmlFor="member-search"
              className="mb-2 block text-xs text-muted"
            >
              Caută după nume sau email
            </label>
            <Input
              id="member-search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Caută un membru…"
            />
          </div>
          <div>
            <label
              htmlFor="member-filter"
              className="mb-2 block text-xs text-muted"
            >
              Abonament
            </label>
            <select
              id="member-filter"
              className="form-select"
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            >
              <option value="toti">Toți membrii</option>
              <option value="activ">Cu abonament activ</option>
              <option value="inactiv">Fără abonament activ</option>
            </select>
          </div>
          <Button type="submit">
            <Search size={17} />
            Caută
          </Button>
        </form>
        <Add onClick={() => go("/membri/nou")}>Adaugă membru</Add>
      </div>
      <Feedback loading={loading} error={error} retry={reload} />
      {data && (
        <>
          <Table
            rows={data.members}
            columns={[
              ...nameColumns,
              { key: "email", label: "Email" },
              { key: "telefon", label: "Telefon" },
              { key: "data_inscriere", label: "Înscriere", format: "date" },
              {
                key: "abonament_activ",
                label: "Abonament activ",
                format: "status",
              },
            ]}
            actions={(row) => (
              <>
                <Button
                  variant="outline"
                  onClick={() => go(`/membri/${row.id_membru}/editare`)}
                >
                  Editează
                </Button>
                <Button
                  variant="ghost"
                  onClick={() => go(`/membri/${row.id_membru}/istoric`)}
                >
                  Istoric
                </Button>
              </>
            )}
            caption="Membri"
          />
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
            <p>
              {data.total} membri · pagina {data.page} din{" "}
              {Math.max(1, Math.ceil(data.total / 20))}
            </p>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={data.page <= 1}
                onClick={() => paginate(data.page - 1)}
              >
                Înapoi
              </Button>
              <Button
                variant="outline"
                disabled={data.page * 20 >= data.total}
                onClick={() => paginate(data.page + 1)}
              >
                Înainte
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
export function MemberHistory({ path, go }: { path: string; go: Props["go"] }) {
  const { data, loading, error, reload } = useApi<{
    member: Row;
    subscriptions: Row[];
    payments: Row[];
    reservations: Row[];
    appointments: Row[];
  }>(path);
  if (!data) return <Feedback loading={loading} error={error} retry={reload} />;
  return (
    <div className="space-y-7">
      <Button variant="ghost" onClick={() => go("/membri")}>
        <ArrowLeft size={17} /> Înapoi la membri
      </Button>
      <Card>
        <h2 className="text-2xl font-semibold">
          {data.member.nume} {data.member.prenume}
        </h2>
        <p className="mt-2 text-muted">
          {data.member.email} · {data.member.telefon || "Fără telefon"}
        </p>
        <p className="mt-2 text-sm text-muted">
          Membru din {dateLabel(data.member.data_inscriere)}
        </p>
      </Card>
      <Profile memberId={path.split("/")[2]} />
      <Notice>
        Istoric de abonamente, plăți, rezervări și programări. Listele afișează
        cele mai recente 100 de abonamente și câte 200 de înregistrări pentru
        celelalte categorii.
      </Notice>
      <Section title="Abonamente">
        <Table
          rows={data.subscriptions}
          columns={[
            { key: "denumire", label: "Abonament" },
            { key: "data_start", label: "Început", format: "date" },
            { key: "data_sfarsit", label: "Sfârșit", format: "date" },
            { key: "status", label: "Status înregistrat", format: "status" },
          ]}
        />
      </Section>
      <Section title="Plăți">
        <Table rows={data.payments} columns={paymentColumns} />
      </Section>
      <Section title="Rezervări clase">
        <Table
          rows={data.reservations}
          columns={[
            { key: "denumire", label: "Clasă" },
            timeColumn,
            { key: "status", label: "Status", format: "status" },
          ]}
        />
      </Section>
      <Section title="Programări personale">
        <Table
          rows={data.appointments}
          columns={[
            ...nameColumns.map((column) => ({
              ...column,
              label: `Antrenor ${column.label.toLowerCase()}`,
            })),
            timeColumn,
            { key: "durata_minute", label: "Minute" },
            { key: "status", label: "Status", format: "status" },
          ]}
        />
      </Section>
    </div>
  );
}
export function Trainers({ user, go }: Props) {
  const { data, loading, error, reload } = useApi<Lists>("/antrenori");
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-3">
        <Add onClick={() => go("/antrenori/nou")}>Adaugă antrenor</Add>
        <Button variant="outline" onClick={() => go("/programari")}>
          Programări personale
        </Button>
        <Button
          variant="outline"
          onClick={() => go("/antrenori/specializari/nou")}
        >
          Specializare nouă
        </Button>
      </div>
      <Feedback loading={loading} error={error} retry={reload} />
      {data && (
        <Table
          rows={data.trainers}
          columns={[
            ...nameColumns,
            { key: "email", label: "Email" },
            { key: "telefon", label: "Telefon" },
            { key: "data_angajare", label: "Angajare", format: "date" },
            ...(user.rol === "ADMIN"
              ? [{ key: "salariu", label: "Salariu", format: "money" as const }]
              : []),
          ]}
          actions={(row) => (
            <>
              <Button
                variant="outline"
                onClick={() => go(`/antrenori/${row.id_antrenor}/editare`)}
              >
                Profil
              </Button>
              <Button
                variant="ghost"
                onClick={() => go(`/antrenori/${row.id_antrenor}/specializari`)}
              >
                Specializări
              </Button>
            </>
          )}
          caption="Antrenori · maximum 200"
        />
      )}
    </div>
  );
}
export function Subscriptions({ user, go, notify }: Props) {
  const state = useApi<Lists>("/abonamente");
  const command = useCommand(state.reload, notify);
  async function activate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(
      new FormData(event.currentTarget).entries(),
    ) as Record<string, string>;
    await command.run("/abonamente/alegere", values);
  }
  if (!state.data)
    return (
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
    );
  const { plans, subscriptions: rows, members } = state.data;
  return (
    <div className="space-y-7">
      {user.rol === "ADMIN" && (
        <Add onClick={() => go("/abonamente/tipuri/nou")}>
          Tip nou de abonament
        </Add>
      )}
      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        {plans.map((plan) => (
          <Card key={String(plan.id_tip)}>
            <p className="eyebrow">{plan.durata_zile} zile</p>
            <h2 className="mt-3 text-xl font-semibold">{plan.denumire}</h2>
            <p className="my-4 text-3xl font-semibold">{money(plan.pret)}</p>
            <p className="text-sm text-muted">
              {plan.descriere || "Fără descriere suplimentară."}
            </p>
            {user.rol === "ADMIN" && (
              <Button
                className="mt-5"
                variant="outline"
                onClick={() => go(`/abonamente/tipuri/${plan.id_tip}/editare`)}
              >
                Editează tipul
              </Button>
            )}
          </Card>
        ))}
      </div>
      {!plans.length && <Notice>Catalogul de abonamente este gol.</Notice>}
      <Section title="Activează un abonament">
        <Card>
          <form
            className="grid items-end gap-4 sm:grid-cols-2"
            onSubmit={activate}
          >
            {user.rol === "ADMIN" && (
              <label className="text-sm">
                Membru
                <select name="id_membru" className="form-select mt-2" required>
                  <option value="">Alege membrul…</option>
                  {members.map((row) => (
                    <option
                      value={String(row.id_membru)}
                      key={String(row.id_membru)}
                    >
                      {row.nume} {row.prenume}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="text-sm">
              Tip abonament
              <select name="id_tip" className="form-select mt-2" required>
                <option value="">Alege abonamentul…</option>
                {plans.map((row) => (
                  <option value={String(row.id_tip)} key={String(row.id_tip)}>
                    {row.denumire} · {money(row.pret)}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              Data de început
              <Input
                className="mt-2"
                name="data_start"
                type="date"
                min={today()}
                defaultValue={today()}
                required
              />
            </label>
            <label className="flex min-h-11 items-center gap-3 text-sm sm:col-span-2">
              <input
                type="checkbox"
                name="confirm"
                value="da"
                required
                className="h-5 w-5 shrink-0 accent-primary"
              />
              Confirm activarea. Această operație nu înregistrează o plată.
            </label>
            <Button disabled={command.busy || !plans.length} type="submit">
              {command.busy ? "Se activează…" : "Activează abonamentul"}
            </Button>
          </form>
        </Card>
      </Section>
      {command.error && <p role="alert">{command.error}</p>}
      <Section
        title={
          user.rol === "MEMBRU" ? "Abonamentele mele" : "Abonamentele membrilor"
        }
      >
        <p className="text-xs text-muted">
          Ultimele 100 de abonamente. Data de expirare este exclusivă.
        </p>
        <Table
          rows={rows}
          columns={subscriptionColumns}
          actions={
            user.rol === "ADMIN"
              ? (row) =>
                  ["ACTIV", "SUSPENDAT"].includes(String(row.status_afisat)) ? (
                    <>
                      <Button
                        variant="outline"
                        disabled={command.busy}
                        onClick={() =>
                          command.run(
                            `/abonamente/${row.id_abonament}/status`,
                            {
                              status:
                                row.status_afisat === "ACTIV"
                                  ? "SUSPENDAT"
                                  : "ACTIV",
                            },
                          )
                        }
                      >
                        {row.status_afisat === "ACTIV"
                          ? "Suspendă"
                          : "Reactivează"}
                      </Button>
                      <Button
                        variant="ghost"
                        disabled={command.busy}
                        onClick={() => {
                          if (
                            window.confirm(
                              "Anulezi abonamentul? Perioada și plățile rămân în istoric, iar abonamentul nu va putea fi redeschis.",
                            )
                          )
                            command.run(
                              `/abonamente/${row.id_abonament}/status`,
                              { status: "ANULAT" },
                            );
                        }}
                      >
                        Anulează
                      </Button>
                    </>
                  ) : null
              : undefined
          }
        />
      </Section>
    </div>
  );
}
function SimulatedPayments({ reloadPayments, notify }: {
  reloadPayments: () => void;
  notify: Props["notify"];
}) {
  const state = useApi<{ subscriptions: Row[] }>("/plati/simulare");
  const command = useCommand(() => {
    state.reload();
    reloadPayments();
  }, notify);
  return (
    <Section title="Plată simulată">
      <p className="mb-4 text-sm text-muted">
        Alege un abonament. Nu se debitează bani, iar plata rămâne în așteptare
        până la confirmarea administratorului.
      </p>
      <Feedback loading={state.loading} error={state.error} retry={state.reload} />
      {command.error && <p role="alert">{command.error}</p>}
      {state.data && (
        <Table
          rows={state.data.subscriptions}
          columns={[
            { key: "denumire", label: "Abonament" },
            { key: "data_start", label: "Început", format: "date" },
            { key: "data_sfarsit", label: "Expirare", format: "date" },
            { key: "pret", label: "Sumă", format: "money" },
          ]}
          actions={(row) => (
            <Button disabled={command.busy} onClick={() =>
              command.run(`/plati/simulare/${row.id_abonament}`, { pret_afisat: String(row.pret) })
            }>
              Simulează plata
            </Button>
          )}
          caption="Abonamente disponibile pentru plată"
        />
      )}
    </Section>
  );
}
export function Payments({ user, go, notify }: Props) {
  const { data, loading, error, reload } = useApi<Lists>("/plati");
  const command = useCommand(reload, notify);
  return (
    <div className="space-y-5">
      {user.rol === "ADMIN" && (
        <Add onClick={() => go("/plati/nou")}>Înregistrează plată</Add>
      )}
      {user.rol === "MEMBRU" && <SimulatedPayments reloadPayments={reload} notify={notify} />}
      <p className="text-xs text-muted">
        Ultimele 200 de plăți. Numai plățile efectuate intră în încasări.
      </p>
      <Feedback loading={loading} error={error} retry={reload} />
      {command.error && <p role="alert">{command.error}</p>}
      {data && (
        <Table rows={data.payments} columns={paymentColumns}
          actions={user.rol === "ADMIN" ? (row) =>
            row.status_plata === "IN_ASTEPTARE" && (
              <Button disabled={command.busy} onClick={() =>
                command.run(`/plati/${row.id_plata}/confirmare`)
              }>
                Confirmă plata
              </Button>
            ) : undefined}
        />
      )}
    </div>
  );
}
export function Classes({ user, go, notify }: Props) {
  const state = useApi<Lists>("/clase");
  const command = useCommand(state.reload, notify);
  if (!state.data)
    return (
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
    );
  const { classes, reservations } = state.data;
  return (
    <div className="space-y-7">
      <div className="flex flex-wrap gap-3">
        {user.rol === "ADMIN" && (
          <Add onClick={() => go("/clase/nou")}>Adaugă clasă</Add>
        )}
        <Button variant="outline" onClick={() => go("/calendar")}>
          Calendar
        </Button>
      </div>
      {command.error && <p role="alert">{command.error}</p>}
      <p className="text-xs text-muted">
        Maximum 200 de clase. Locurile sunt reverificate la rezervare.
      </p>
      <Table
        rows={classes}
        columns={[
          { key: "denumire", label: "Clasă" },
          {
            key: "antrenor_nume",
            label: "Antrenor",
            render: (row) => `${row.antrenor_nume} ${row.antrenor_prenume}`,
          },
          timeColumn,
          { key: "durata_minute", label: "Minute" },
          {
            key: "capacitate",
            label: "Locuri disponibile",
            render: (row) =>
              `${Math.max(0, Number(row.capacitate) - Number(row.inscrisi))} / ${row.capacitate}`,
          },
        ]}
        actions={(row) =>
          user.rol === "MEMBRU" ? (
            <Button
              disabled={
                command.busy ||
                Number(row.inscrisi) >= Number(row.capacitate) ||
                new Date(String(row.data_ora_start)) <= new Date() ||
                reservations.some(
                  (res) =>
                    res.id_clasa === row.id_clasa &&
                    res.status === "CONFIRMATA",
                )
              }
              onClick={() => command.run(`/clase/${row.id_clasa}/rezervare`)}
            >
              Rezervă
            </Button>
          ) : (
            <>
              {user.rol === "ADMIN" && (
                <Button
                  variant="outline"
                  onClick={() => go(`/clase/${row.id_clasa}/editare`)}
                >
                  Editează
                </Button>
              )}
              <Button
                variant="ghost"
                onClick={() => go(`/clase/${row.id_clasa}/participanti`)}
              >
                Participanți
              </Button>
            </>
          )
        }
        caption="Clase fitness"
      />
      {user.rol === "MEMBRU" && (
        <Section title="Rezervările mele">
          <Table
            rows={reservations}
            columns={[
              { key: "denumire", label: "Clasă" },
              timeColumn,
              { key: "status", label: "Status", format: "status" },
            ]}
            actions={(row) =>
              row.status === "CONFIRMATA" && row.viitoare ? (
                <Button
                  variant="outline"
                  disabled={command.busy}
                  onClick={() =>
                    command.run(`/rezervari/${row.id_rezervare}/anulare`)
                  }
                >
                  Anulează rezervarea
                </Button>
              ) : null
            }
          />
        </Section>
      )}
    </div>
  );
}
export function Participants({ path, go }: { path: string; go: Props["go"] }) {
  const state = useApi<{ item: Row; participants: Row[] }>(path);
  return (
    <div className="space-y-5">
      <Button variant="ghost" onClick={() => go("/clase")}>
        <ArrowLeft size={17} />
        Înapoi
      </Button>
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
      {state.data && (
        <Section title={String(state.data.item.denumire)}>
          <Table
            rows={state.data.participants}
            columns={[
              ...nameColumns,
              { key: "status", label: "Status", format: "status" },
            ]}
          />
        </Section>
      )}
    </div>
  );
}
export function Appointments({ user, go, notify }: Props) {
  const state = useApi<Lists>("/programari");
  const command = useCommand(state.reload, notify);
  return (
    <div className="space-y-5">
      <Add onClick={() => go("/programari/nou")}>Programare nouă</Add>
      {command.error && <p role="alert">{command.error}</p>}
      <p className="text-xs text-muted">
        Ultimele 200 de programări. Finalizarea este permisă după încheierea
        ședinței.
      </p>
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
      {state.data && (
        <Table
          rows={state.data.appointments}
          columns={[
            {
              key: "membru_nume",
              label: "Membru",
              render: (row) => `${row.membru_nume} ${row.membru_prenume}`,
            },
            {
              key: "antrenor_nume",
              label: "Antrenor",
              render: (row) => `${row.antrenor_nume} ${row.antrenor_prenume}`,
            },
            timeColumn,
            { key: "durata_minute", label: "Minute" },
            { key: "status", label: "Status", format: "status" },
          ]}
          actions={(row) =>
            row.status === "PROGRAMATA" ? (
              <>
                {(user.rol !== "MEMBRU" || row.viitoare) && (
                  <Button
                    disabled={command.busy}
                    variant="outline"
                    onClick={() =>
                      command.run(`/programari/${row.id_programare}/status`, {
                        status: "ANULATA",
                      })
                    }
                  >
                    Anulează
                  </Button>
                )}
                {user.rol !== "MEMBRU" &&
                  new Date(String(row.data_ora_start)).getTime() +
                    Number(row.durata_minute) * 60000 <=
                    Date.now() && (
                    <Button
                      disabled={command.busy}
                      onClick={() =>
                        command.run(`/programari/${row.id_programare}/status`, {
                          status: "FINALIZATA",
                        })
                      }
                    >
                      Finalizează
                    </Button>
                  )}
              </>
            ) : null
          }
          caption="Programări personale"
        />
      )}
    </div>
  );
}
export function Accounts({ go, notify, query }: Props & { query: string }) {
  const filters = new URLSearchParams(query);
  const search = filters.get("q") || "";
  const role = filters.get("rol") || "";
  const status = filters.get("stare") || "";
  const state = useApi<{ accounts: Row[]; page: number; has_next: boolean }>(
    query ? `/conturi?${query}` : "/conturi",
  );
  const command = useCommand(state.reload, notify);
  const page = state.data?.page ?? 1;
  function updateFilters(values: Record<string, string>) {
    const next = new URLSearchParams({
      q: search, rol: role, stare: status, pagina: "1", ...values,
    });
    go(`/conturi?${next}`);
  }
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-3">
        <Add onClick={() => go("/conturi/nou/MEMBRU")}>Cont membru</Add>
        <Add onClick={() => go("/conturi/nou/ANTRENOR")}>Cont antrenor</Add>
      </div>
      <Notice>
        Fiecare persoană se conectează cu username-ul și parola contului
        propriu. Rolul este stabilit în backend. Crearea unui profil de membru
        sau antrenor nu creează automat contul.
        Înscrierile publice se activează prin e-mail. Pentru celelalte conturi inactive,
        folosește butonul „Activează”.
      </Notice>
      <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        updateFilters({ q: String(form.get("q") || "").trim() });
      }}>
        <label className="min-w-[12rem] flex-1 space-y-1 text-sm">
          Caută după username sau email
          <Input key={search} type="search" name="q" defaultValue={search} maxLength={100} />
        </label>
        <Button type="submit" variant="outline">Caută</Button>
        <label className="space-y-1 text-sm">
          Rol
          <select className="form-select" value={role}
            onChange={(event) => updateFilters({ rol: event.target.value })}>
            <option value="">Toate rolurile</option>
            <option value="MEMBRU">Membru</option>
            <option value="ANTRENOR">Antrenor</option>
            <option value="ADMIN">Administrator</option>
          </select>
        </label>
        <label className="space-y-1 text-sm">
          Stare
          <select className="form-select" value={status}
            onChange={(event) => updateFilters({ stare: event.target.value })}>
            <option value="">Toate stările</option>
            <option value="inactiv">Inactive</option>
            <option value="activ">Active</option>
          </select>
        </label>
      </form>
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
      {command.error && <p role="alert" className="text-sm text-red-600">{command.error}</p>}
      {state.data && (
        <>
        <Table
          rows={state.data.accounts}
          columns={[
            { key: "username", label: "Utilizator" },
            { key: "email", label: "Email" },
            { key: "rol", label: "Rol" },
            { key: "activ", label: "Stare", format: "status" },
          ]}
          actions={(row) =>
            ["MEMBRU", "ANTRENOR"].includes(String(row.rol)) ? (
              <div className="flex flex-wrap gap-2">
                {row.asteapta_email && <span>Așteaptă confirmarea e-mailului</span>}
                {row.activ === false && !row.asteapta_email && (
                  <Button
                    aria-label={`Activează contul ${row.username}`}
                    disabled={command.busy}
                    onClick={() => command.run(`/conturi/${row.id_utilizator}/activare`)}
                  >
                    Activează
                  </Button>
                )}
                <Button
                  variant="outline"
                  onClick={() => go(`/conturi/${row.id_utilizator}/editare${query ? `?${query}` : ""}`)}
                >
                  Editează
                </Button>
              </div>
            ) : null
          }
          caption="Conturi"
        />
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="outline" disabled={page === 1}
            onClick={() => updateFilters({ pagina: String(page - 1) })}>
            Anterioară
          </Button>
          <span className="text-sm">Pagina {page}</span>
          <Button variant="outline" disabled={!state.data.has_next}
            onClick={() => updateFilters({ pagina: String(page + 1) })}>
            Următoarea
          </Button>
        </div>
        </>
      )}
    </div>
  );
}
type CalendarData = {
  weeks: string[][];
  events: Record<string, Row[]>;
  selected: string;
  month: string;
  month_label: string;
  previous: string;
  following: string;
  today: string;
};
export function Calendar({
  user,
  go,
  notify,
  query,
}: Props & { query: string }) {
  const state = useApi<CalendarData>(`/calendar?${query}`);
  const command = useCommand(state.reload, notify);
  if (!state.data)
    return (
      <Feedback
        loading={state.loading}
        error={state.error}
        retry={state.reload}
      />
    );
  const data = state.data;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="icon"
            aria-label="Luna precedentă"
            onClick={() => go(`/calendar?luna=${data.previous}`)}
          >
            <ChevronLeft size={20} />
          </Button>
          <h2 className="text-xl font-semibold">{data.month_label}</h2>
          <Button
            variant="outline"
            size="icon"
            aria-label="Luna următoare"
            onClick={() => go(`/calendar?luna=${data.following}`)}
          >
            <ChevronRight size={20} />
          </Button>
        </div>
        <Button variant="outline" onClick={() => go("/programari/nou")}>
          Programare nouă
        </Button>
      </div>
      <Card className="p-2 sm:p-5">
        <div className="grid grid-cols-7 gap-1">
          {["L", "Ma", "Mi", "J", "V", "S", "D"].map((day) => (
            <div
              key={day}
              className="py-3 text-center text-xs font-semibold text-muted"
            >
              {day}
            </div>
          ))}
          {data.weeks.flat().map((day) => {
            const events = data.events[day] || [];
            return (
              <button
                key={day}
                onClick={() => go(`/calendar?luna=${data.month}&zi=${day}`)}
                aria-pressed={day === data.selected}
                aria-label={`${dateLabel(day)}, ${events.length} activități`}
                className={`min-h-16 min-w-0 rounded-xl border p-1 text-left transition-colors sm:min-h-28 sm:p-3 ${day === data.selected ? "border-primary bg-primary/10" : "border-transparent hover:bg-accent"} ${day.slice(0, 7) !== data.month.slice(0, 7) ? "opacity-40" : ""}`}
                disabled={day.slice(0, 7) !== data.month.slice(0, 7)}
              >
                <span
                  className={`inline-flex h-7 w-7 items-center justify-center rounded-full text-sm ${day === data.today ? "bg-primary text-white" : ""}`}
                >
                  {Number(day.slice(-2))}
                </span>
                {events.length > 0 && (
                  <>
                    <span className="mt-1 block text-center text-[10px] text-primary sm:hidden">
                      {events.length} act.
                    </span>
                    <div className="mt-2 hidden space-y-1 sm:block">
                      {events.slice(0, 2).map((event, index) => (
                        <p
                          key={index}
                          className="truncate rounded bg-accent px-1 py-0.5 text-[10px]"
                        >
                          {String(event.data_ora_start).slice(11, 16)} ·{" "}
                          {event.denumire || "Programare"}
                        </p>
                      ))}
                      {events.length > 2 && (
                        <span className="text-[10px] text-muted">
                          +{events.length - 2}
                        </span>
                      )}
                    </div>
                  </>
                )}
              </button>
            );
          })}
        </div>
      </Card>
      {command.error && <p role="alert">{command.error}</p>}
      <Section title={`Agenda · ${dateLabel(data.selected)}`}>
        <div className="space-y-3">
          {(data.events[data.selected] || []).map((event, index) => (
            <Card
              key={index}
              className="flex flex-wrap items-center justify-between gap-4"
            >
              <div>
                <p className="font-semibold">
                  {event.denumire || "Programare personală"}
                </p>
                <p className="mt-2 text-sm text-muted">
                  {dateLabel(event.data_ora_start)} · {event.durata_minute} min
                  {event.kind === "class" &&
                    ` · ${Math.max(0, Number(event.capacitate) - Number(event.inscrisi))} locuri libere`}
                </p>
              </div>
              {user.rol === "MEMBRU" &&
                event.kind === "class" &&
                new Date(String(event.data_ora_start)) > new Date() && (
                  <Button
                    disabled={
                      command.busy ||
                      Boolean(event.rezervata) ||
                      Number(event.inscrisi) >= Number(event.capacitate)
                    }
                    onClick={() =>
                      command.run(`/clase/${event.id_clasa}/rezervare`)
                    }
                  >
                    {event.rezervata ? "Rezervată" : "Rezervă"}
                  </Button>
                )}
            </Card>
          ))}
          {!(data.events[data.selected] || []).length && (
            <Notice>Nu există activități în această zi.</Notice>
          )}
        </div>
      </Section>
    </div>
  );
}

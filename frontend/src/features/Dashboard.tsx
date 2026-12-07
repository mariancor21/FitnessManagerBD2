import { Activity, CalendarDays, CreditCard, Users } from "lucide-react";
import { lazy, Suspense } from "react";
import type { Series } from "./Charts";
import { Card } from "@/components/ui/card";
import { Feedback, Section, Table } from "@/components/dashboard/shared";
import { dateLabel, money, useApi, type Row, type User } from "@/lib/api";

const LazyCharts = lazy(() => import("./Charts"));
function Charts({ series }: { series: Series[] }) {
  return (
    <Suspense fallback={<p role="status">Se încarcă graficele…</p>}>
      <LazyCharts series={series} />
    </Suspense>
  );
}
export type NotificationsData = { upcoming: Row[]; expiring: Row[] };
type DashboardData = {
  stats: Row;
  recent: Row[];
  active: Row[];
  upcoming: Row[];
  revenue?: { total: string };
  series?: Series[];
  notifications: NotificationsData;
};
export function Notifications({
  data,
  showExpiring = true,
}: {
  data: NotificationsData;
  showExpiring?: boolean;
}) {
  return (
    <div className={`grid gap-6 ${showExpiring ? "lg:grid-cols-2" : ""}`}>
      {showExpiring && (
        <Card>
          <h2 className="mb-5 text-lg font-semibold">Abonamente care expiră</h2>
          <p className="mb-4 text-xs text-muted">
            Următoarele 7 zile · maximum 20
          </p>
          {data.expiring.length ? (
            <ul className="space-y-3">
              {data.expiring.map((row) => (
                <li
                  key={String(row.id_abonament)}
                  className="rounded-xl border border-border p-4"
                >
                  <p className="font-medium">
                    {row.nume} {row.prenume} · {row.denumire}
                  </p>
                  <p className="mt-1 text-sm text-muted">
                    Expiră {dateLabel(row.data_sfarsit)} · {row.zile_ramase}{" "}
                    zile rămase
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">
              Nu există abonamente care expiră în acest interval.
            </p>
          )}
        </Card>
      )}
      <Card>
        <h2 className="mb-5 text-lg font-semibold">Programări viitoare</h2>
        <p className="mb-4 text-xs text-muted">
          Următoarele 7 zile · maximum 20
        </p>
        {data.upcoming.length ? (
          <ul className="space-y-3">
            {data.upcoming.map((row) => (
              <li
                key={String(row.id_programare)}
                className="rounded-xl border border-border p-4"
              >
                <p className="font-medium">
                  {row.membru_nume} {row.membru_prenume}
                </p>
                <p className="mt-1 text-sm text-muted">
                  {dateLabel(row.data_ora_start)} · {row.durata_minute} min
                </p>
                <p className="text-xs text-muted">
                  Antrenor: {row.antrenor_nume} {row.antrenor_prenume}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted">
            Nu există programări viitoare în acest interval.
          </p>
        )}
      </Card>
    </div>
  );
}
export function Dashboard({ user }: { user: User }) {
  const { data, loading, error, reload } = useApi<DashboardData>("/dashboard");
  if (!data) return <Feedback loading={loading} error={error} retry={reload} />;
  const stats =
    user.rol === "ADMIN"
      ? [
          { label: "Membri înscriși", value: data.stats.membri, icon: Users },
          {
            label: "Abonamente active",
            value: data.stats.abonamente,
            icon: CreditCard,
          },
          {
            label: "Încasări luna curentă",
            value: money(data.revenue?.total),
            icon: Activity,
          },
          {
            label: "Clase viitoare",
            value: data.stats.clase,
            icon: CalendarDays,
          },
        ]
      : user.rol === "MEMBRU"
        ? [
            {
              label: "Abonamentele mele active",
              value: data.stats.abonamente,
              icon: CreditCard,
            },
            {
              label: "Rezervări confirmate",
              value: data.stats.rezervari,
              icon: Activity,
            },
            {
              label: "Programări viitoare",
              value: data.stats.programari,
              icon: CalendarDays,
            },
          ]
        : [
            {
              label: "Clasele mele viitoare",
              value: data.stats.clase,
              icon: Activity,
            },
            {
              label: "Programările mele viitoare",
              value: data.stats.programari,
              icon: CalendarDays,
            },
          ];
  return (
    <div className="space-y-7">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label}>
            <stat.icon className="mb-5 text-primary" size={24} />
            <p className="text-sm text-muted">{stat.label}</p>
            <p className="mt-2 text-3xl font-semibold tracking-tight">
              {stat.value ?? 0}
            </p>
          </Card>
        ))}
      </div>
      {data.series && <Charts series={data.series} />}
      <Notifications
        data={data.notifications}
        showExpiring={user.rol !== "ANTRENOR"}
      />
      {user.rol === "ADMIN" && (
        <Section title="Membri înscriși recent">
          <Table
            rows={data.recent}
            columns={[
              { key: "nume", label: "Nume" },
              { key: "prenume", label: "Prenume" },
              { key: "data_inscriere", label: "Înscriere", format: "date" },
            ]}
            caption="Ultimii 5 membri"
          />
        </Section>
      )}
      {user.rol === "MEMBRU" && (
        <Section title="Abonamentele mele active">
          <Table
            rows={data.active}
            columns={[
              { key: "denumire", label: "Abonament" },
              { key: "data_start", label: "Început", format: "date" },
              { key: "data_sfarsit", label: "Expirare", format: "date" },
            ]}
          />
        </Section>
      )}
    </div>
  );
}
export function Reports() {
  const { data, loading, error, reload } = useApi<{ series: Series[] }>(
    "/rapoarte",
  );
  if (!data) return <Feedback loading={loading} error={error} retry={reload} />;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-3">
        <a className="action-link" href="/api/v1/rapoarte/plati.csv">
          Export plăți CSV
        </a>
        <a className="action-link" href="/api/v1/rapoarte/evolutie.csv">
          Export statistici CSV
        </a>
      </div>
      <Charts series={data.series} />
      <Table
        rows={data.series}
        columns={[
          { key: "luna", label: "Lună" },
          { key: "incasari", label: "Încasări", format: "money" },
          { key: "inscrieri", label: "Înscrieri" },
          { key: "membri_total", label: "Membri total" },
        ]}
        caption="Rapoarte lunare"
      />
    </div>
  );
}
export function NotificationPage({ user }: { user: User }) {
  const { data, loading, error, reload } =
    useApi<NotificationsData>("/notificari");
  return data ? (
    <Notifications data={data} showExpiring={user.rol !== "ANTRENOR"} />
  ) : (
    <Feedback loading={loading} error={error} retry={reload} />
  );
}

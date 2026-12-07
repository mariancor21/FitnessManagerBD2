import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { dateLabel, money, type Row } from "@/lib/api";

export function Feedback({
  loading,
  error,
  retry,
}: {
  loading: boolean;
  error: string;
  retry?: () => void;
}) {
  if (loading)
    return (
      <p
        role="status"
        className="rounded-2xl border border-border bg-card p-6 text-muted"
      >
        Se încarcă datele…
      </p>
    );
  if (error)
    return (
      <div
        role="alert"
        className="rounded-2xl border border-red-400/40 bg-card p-6"
      >
        <p>{error}</p>
        {retry && (
          <Button className="mt-4" variant="outline" onClick={retry}>
            Încearcă din nou
          </Button>
        )}
      </div>
    );
  return null;
}
export type Column = {
  key: string;
  label: string;
  format?: "date" | "money" | "status";
  render?: (row: Row) => ReactNode;
};
export function Status({ value }: { value: unknown }) {
  const text = String(value ?? "—");
  const good = [
    "ACTIV",
    "EFECTUATA",
    "CONFIRMATA",
    "PROGRAMATA",
    "true",
  ].includes(text);
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${good ? "bg-primary/15 text-primary" : "bg-accent text-muted"}`}
    >
      {text === "true"
        ? "Activ"
        : text === "false"
          ? "Inactiv"
          : text.replace(/_/g, " ")}
    </span>
  );
}
export function Table({
  rows,
  columns,
  actions,
  caption = "Înregistrări",
}: {
  rows: Row[];
  columns: Column[];
  actions?: (row: Row) => ReactNode;
  caption?: string;
}) {
  return (
    <div
      className="overflow-x-auto rounded-2xl border border-border bg-card"
      role="region"
      tabIndex={0}
      aria-label={caption}
    >
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="border-b border-border bg-accent/50 text-muted">
          <tr>
            {columns.map((column) => (
              <th
                scope="col"
                className="whitespace-nowrap px-5 py-4 font-medium"
                key={column.key}
              >
                {column.label}
              </th>
            ))}
            {actions && (
              <th scope="col" className="px-5 py-4">
                Acțiuni
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr
              className="border-b border-border last:border-0 hover:bg-accent/30"
              key={String(
                row.id_utilizator ??
                  row.id_plata ??
                  row.id_abonament ??
                  row.id_rezervare ??
                  row.id_programare ??
                  row.id_clasa ??
                  row.id_membru ??
                  row.id_antrenor ??
                  index,
              )}
            >
              {columns.map((column) => (
                <td className="px-5 py-4" key={column.key}>
                  {column.render ? (
                    column.render(row)
                  ) : column.format === "date" ? (
                    dateLabel(row[column.key])
                  ) : column.format === "money" ? (
                    money(row[column.key])
                  ) : column.format === "status" ? (
                    <Status value={row[column.key]} />
                  ) : (
                    String(row[column.key] ?? "—")
                  )}
                </td>
              ))}
              {actions && (
                <td className="px-5 py-3">
                  <div className="flex flex-wrap gap-2">{actions(row)}</div>
                </td>
              )}
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td
                colSpan={columns.length + (actions ? 1 : 0)}
                className="p-10 text-center text-muted"
              >
                Nu există înregistrări pentru selecția curentă.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
export function Section({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}
export function Notice({ children }: { children: ReactNode }) {
  return <Card className="bg-accent text-sm leading-6">{children}</Card>;
}

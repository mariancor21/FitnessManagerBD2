import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Bar,
  BarChart,
} from "recharts";
import { useReducedMotion } from "motion/react";
import { Card } from "@/components/ui/card";
import { Table } from "@/components/dashboard/shared";
import { money } from "@/lib/api";
export type Series = {
  luna: string;
  incasari: string;
  inscrieri: number;
  membri_total: number;
};
export default function Charts({ series }: { series: Series[] }) {
  const reduce = useReducedMotion();
  const data = series.map((row) => ({
    ...row,
    incasari: Number(row.incasari),
  }));
  return (
    <div className="grid min-w-0 gap-6 xl:grid-cols-2">
      <Card className="min-w-0">
        <h2 className="text-lg font-semibold">Încasări lunare</h2>
        <p className="mt-1 text-xs text-muted">
          RON · numai plăți efectuate · ultimele 12 luni
        </p>
        <div
          className="mt-6 h-64 w-full"
          role="img"
          aria-label="Grafic încasări lunare, valorile sunt disponibile în tabelul de mai jos"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data}>
              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
                stroke="hsl(var(--border))"
              />
              <XAxis
                dataKey="luna"
                tick={{ fontSize: 11, fill: "hsl(var(--muted))" }}
              />
              <YAxis
                width={60}
                tick={{ fontSize: 11, fill: "hsl(var(--muted))" }}
              />
              <Tooltip
                formatter={(value) => money(value)}
                contentStyle={{
                  background: "hsl(var(--card))",
                  borderColor: "hsl(var(--border))",
                  borderRadius: 12,
                }}
              />
              <Area
                name="Încasări"
                type="monotone"
                dataKey="incasari"
                stroke="hsl(var(--primary))"
                fill="hsl(var(--primary))"
                fillOpacity={0.15}
                strokeWidth={3}
                isAnimationActive={!reduce}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <Card className="min-w-0">
        <h2 className="text-lg font-semibold">Membri noi</h2>
        <p className="mt-1 text-xs text-muted">
          Înscrieri pe lună · ultimele 12 luni
        </p>
        <div
          className="mt-6 h-64 w-full"
          role="img"
          aria-label="Grafic înscrieri lunare, valorile sunt disponibile în tabelul de mai jos"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data}>
              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
                stroke="hsl(var(--border))"
              />
              <XAxis
                dataKey="luna"
                tick={{ fontSize: 11, fill: "hsl(var(--muted))" }}
              />
              <YAxis
                allowDecimals={false}
                width={40}
                tick={{ fontSize: 11, fill: "hsl(var(--muted))" }}
              />
              <Tooltip
                contentStyle={{
                  background: "hsl(var(--card))",
                  borderColor: "hsl(var(--border))",
                  borderRadius: 12,
                }}
              />
              <Bar
                name="Înscrieri"
                dataKey="inscrieri"
                fill="hsl(var(--primary))"
                radius={[6, 6, 0, 0]}
                isAnimationActive={!reduce}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <div className="xl:col-span-2">
        <details>
          <summary className="mb-4 cursor-pointer text-sm text-muted">
            Vezi valorile graficelor în tabel
          </summary>
          <Table
            rows={data}
            columns={[
              { key: "luna", label: "Lună" },
              { key: "incasari", label: "Încasări", format: "money" },
              { key: "inscrieri", label: "Înscrieri" },
              { key: "membri_total", label: "Membri total" },
            ]}
            caption="Statistici lunare"
          />
        </details>
      </div>
    </div>
  );
}

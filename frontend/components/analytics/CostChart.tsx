"use client";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import type { CostRecord } from "@/lib/types";

export function CostChart({ records }: { records: CostRecord[] }) {
  const data = records.map((r) => ({
    date: new Date(r.date).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    predicted: Number((r.predicted_cost * 1000).toFixed(4)),
    actual: Number((r.actual_cost * 1000).toFixed(4)),
    queries: r.query_count,
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
        <XAxis
          dataKey="date"
          tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
          tickLine={false}
        />
        <YAxis
          tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
          tickLine={false}
          axisLine={false}
          unit="m$"
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "hsl(var(--card))",
            border: "1px solid hsl(var(--border))",
            borderRadius: "6px",
            fontSize: "12px",
          }}
          formatter={(value: number) => [`${value}m$`, undefined]}
        />
        <Legend />
        <Line
          type="monotone"
          dataKey="predicted"
          stroke="hsl(var(--primary))"
          strokeWidth={2}
          dot={false}
          name="Predicted"
        />
        <Line
          type="monotone"
          dataKey="actual"
          stroke="#10b981"
          strokeWidth={2}
          dot={false}
          name="Actual"
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

"use client";
import { useState, useEffect } from "react";
import { analyticsApi } from "@/lib/api";
import { CostChart } from "@/components/analytics/CostChart";
import { UsageStats } from "@/components/analytics/UsageStats";
import type { CostRecord, AnalyticsSummary } from "@/lib/types";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

const emptySummary: AnalyticsSummary = {
  total_cost_30d: 0,
  total_queries_30d: 0,
  avg_ragas_7d: { faithfulness: 0, answer_relevancy: 0, context_precision: 0 },
};

export default function AnalyticsPage() {
  const [costRecords, setCostRecords] = useState<CostRecord[]>([]);
  const [summary, setSummary] = useState<AnalyticsSummary>(emptySummary);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([analyticsApi.costs(30), analyticsApi.summary()])
      .then(([costsData, summaryData]) => {
        setCostRecords(costsData.records);
        setSummary(summaryData);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const ragsBarData = [
    { metric: "Faithfulness", score: summary.avg_ragas_7d.faithfulness * 100 },
    { metric: "Relevancy", score: summary.avg_ragas_7d.answer_relevancy * 100 },
    { metric: "Precision", score: summary.avg_ragas_7d.context_precision * 100 },
  ];

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Analytics</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Cost intelligence and evaluation metrics
        </p>
      </div>

      {loading ? (
        <p className="text-muted-foreground text-sm">Loading analytics...</p>
      ) : (
        <>
          <UsageStats summary={summary} />

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-card border rounded-xl p-6">
              <h2 className="font-semibold mb-4">API Cost Over Time (30d)</h2>
              <CostChart records={costRecords} />
            </div>

            <div className="bg-card border rounded-xl p-6">
              <h2 className="font-semibold mb-4">RAGAS Scores (7d avg)</h2>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={ragsBarData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis
                    dataKey="metric"
                    tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
                    tickLine={false}
                    axisLine={false}
                    unit="%"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--card))",
                      border: "1px solid hsl(var(--border))",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                    formatter={(v: number) => [`${v.toFixed(1)}%`]}
                  />
                  <Bar dataKey="score" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

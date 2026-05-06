import { DollarSign, MessageSquare, Brain, Zap } from "lucide-react";
import type { AnalyticsSummary } from "@/lib/types";
import { formatScore } from "@/lib/utils";

export function UsageStats({ summary }: { summary: AnalyticsSummary }) {
  const cards = [
    {
      label: "Total Cost (30d)",
      value: `$${summary.total_cost_30d.toFixed(4)}`,
      icon: DollarSign,
      color: "text-green-400",
    },
    {
      label: "Total Queries (30d)",
      value: summary.total_queries_30d.toString(),
      icon: MessageSquare,
      color: "text-blue-400",
    },
    {
      label: "Faithfulness (7d)",
      value: formatScore(summary.avg_ragas_7d.faithfulness),
      icon: Brain,
      color: "text-purple-400",
    },
    {
      label: "Answer Relevancy (7d)",
      value: formatScore(summary.avg_ragas_7d.answer_relevancy),
      icon: Zap,
      color: "text-yellow-400",
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map(({ label, value, icon: Icon, color }) => (
        <div key={label} className="bg-card border rounded-xl p-4">
          <div className="flex items-center gap-2 mb-3">
            <Icon className={`h-4 w-4 ${color}`} />
            <span className="text-xs text-muted-foreground">{label}</span>
          </div>
          <p className="text-2xl font-bold">{value}</p>
        </div>
      ))}
    </div>
  );
}

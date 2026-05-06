"use client";
import { useState, useEffect, useCallback } from "react";
import { reviewApi } from "@/lib/api";
import type { ReviewItem } from "@/lib/types";
import { ReviewCard } from "@/components/review/ReviewCard";
import { CheckSquare, RefreshCw } from "lucide-react";

export default function ReviewPage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const pending = await reviewApi.pending();
      setItems(pending);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Human Review</h1>
          <p className="text-muted-foreground text-sm mt-1">
            Review and correct AI answers that fell below the confidence threshold
          </p>
        </div>
        <button
          onClick={load}
          disabled={loading}
          className="text-muted-foreground hover:text-foreground transition-colors"
        >
          <RefreshCw className={`h-5 w-5 ${loading ? "animate-spin" : ""}`} />
        </button>
      </div>

      {loading ? (
        <p className="text-muted-foreground text-sm">Loading pending reviews...</p>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
          <CheckSquare className="h-12 w-12 mb-3 opacity-40" />
          <p className="text-sm">No pending reviews — all answers verified!</p>
        </div>
      ) : (
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {items.length} item{items.length !== 1 ? "s" : ""} pending review
          </p>
          {items.map((item) => (
            <ReviewCard key={item.query_log_id} item={item} onAction={load} />
          ))}
        </div>
      )}
    </div>
  );
}

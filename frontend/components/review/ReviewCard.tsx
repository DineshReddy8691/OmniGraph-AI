"use client";
import { useState } from "react";
import type { ReviewItem } from "@/lib/types";
import { reviewApi } from "@/lib/api";
import { CheckCircle, Edit3, Loader2, ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "@/lib/utils";

export function ReviewCard({
  item,
  onAction,
}: {
  item: ReviewItem;
  onAction: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [corrected, setCorrected] = useState(item.original_answer);
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [showSources, setShowSources] = useState(false);

  async function approve() {
    setLoading(true);
    try {
      await reviewApi.approve(item.query_log_id, notes || undefined);
      onAction();
    } finally {
      setLoading(false);
    }
  }

  async function submitCorrection() {
    if (!corrected.trim()) return;
    setLoading(true);
    try {
      await reviewApi.correct(item.query_log_id, corrected, notes || undefined);
      onAction();
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-card border rounded-xl p-6 space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground mb-1">
            {new Date(item.created_at).toLocaleString()}
          </p>
          <h3 className="font-semibold text-sm">{item.query}</h3>
        </div>
        <span
          className={cn(
            "text-xs px-2 py-1 rounded-full shrink-0",
            item.verification_passed
              ? "bg-green-500/20 text-green-400"
              : "bg-yellow-500/20 text-yellow-400"
          )}
        >
          {item.verification_passed ? "Verified" : "Unverified"}
        </span>
      </div>

      <div>
        <p className="text-xs text-muted-foreground mb-1 font-medium">Generated Answer</p>
        {editing ? (
          <textarea
            value={corrected}
            onChange={(e) => setCorrected(e.target.value)}
            className="w-full bg-muted rounded-lg p-3 text-sm min-h-[120px] resize-y outline-none focus:ring-2 ring-primary/50"
          />
        ) : (
          <p className="text-sm bg-muted/50 rounded-lg p-3">{item.original_answer}</p>
        )}
      </div>

      {item.sources.length > 0 && (
        <div>
          <button
            onClick={() => setShowSources(!showSources)}
            className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            {showSources ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
            {item.sources.length} source{item.sources.length !== 1 ? "s" : ""}
          </button>
          {showSources && (
            <div className="mt-2 space-y-2">
              {item.sources.slice(0, 3).map((s, i) => (
                <div key={i} className="text-xs bg-muted/30 rounded p-2 text-muted-foreground line-clamp-2">
                  [{s.index}] {s.text}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <input
        placeholder="Reviewer notes (optional)"
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        className="w-full bg-muted/50 rounded px-3 py-2 text-xs outline-none focus:ring-1 ring-primary/50"
      />

      <div className="flex gap-3">
        {!editing ? (
          <>
            <button
              onClick={approve}
              disabled={loading}
              className="flex items-center gap-2 bg-green-600 hover:bg-green-700 text-white text-xs px-4 py-2 rounded-lg disabled:opacity-50 transition-colors"
            >
              {loading ? <Loader2 className="h-3 w-3 animate-spin" /> : <CheckCircle className="h-3 w-3" />}
              Approve
            </button>
            <button
              onClick={() => setEditing(true)}
              className="flex items-center gap-2 bg-muted hover:bg-muted/80 text-foreground text-xs px-4 py-2 rounded-lg transition-colors"
            >
              <Edit3 className="h-3 w-3" />
              Edit & Correct
            </button>
          </>
        ) : (
          <>
            <button
              onClick={submitCorrection}
              disabled={loading}
              className="flex items-center gap-2 bg-primary hover:bg-primary/90 text-primary-foreground text-xs px-4 py-2 rounded-lg disabled:opacity-50 transition-colors"
            >
              {loading ? <Loader2 className="h-3 w-3 animate-spin" /> : <CheckCircle className="h-3 w-3" />}
              Submit Correction
            </button>
            <button
              onClick={() => { setEditing(false); setCorrected(item.original_answer); }}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              Cancel
            </button>
          </>
        )}
      </div>
    </div>
  );
}

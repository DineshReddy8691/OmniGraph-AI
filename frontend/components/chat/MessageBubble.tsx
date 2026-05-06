"use client";
import { useState } from "react";
import { ChevronDown, ChevronUp, CheckCircle, AlertTriangle, Clock } from "lucide-react";
import type { Message } from "@/lib/types";
import { formatCost, formatScore, cn } from "@/lib/utils";
import { SourcePanel } from "./SourcePanel";

export function MessageBubble({ message }: { message: Message }) {
  const [showSources, setShowSources] = useState(false);
  const { role, content, queryResponse: qr } = message;
  const isUser = role === "user";

  return (
    <div className={cn("flex gap-3 mb-4", isUser ? "flex-row-reverse" : "flex-row")}>
      <div
        className={cn(
          "w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0",
          isUser ? "bg-primary text-primary-foreground" : "bg-accent text-accent-foreground"
        )}
      >
        {isUser ? "U" : "AI"}
      </div>

      <div className={cn("max-w-[80%] space-y-2", isUser ? "items-end" : "items-start")}>
        <div
          className={cn(
            "rounded-lg px-4 py-3 text-sm prose-answer",
            isUser
              ? "bg-primary text-primary-foreground"
              : "bg-card border text-foreground"
          )}
        >
          {content}
        </div>

        {qr && !isUser && (
          <div className="space-y-2">
            {/* Badges */}
            <div className="flex flex-wrap gap-2">
              <span
                className={cn(
                  "inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full font-medium",
                  qr.verification_status
                    ? "bg-green-500/20 text-green-400"
                    : "bg-yellow-500/20 text-yellow-400"
                )}
              >
                {qr.verification_status ? (
                  <CheckCircle className="h-3 w-3" />
                ) : (
                  <AlertTriangle className="h-3 w-3" />
                )}
                {qr.verification_status ? "Verified" : "Unverified"}
              </span>

              <span className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full bg-muted text-muted-foreground">
                <Clock className="h-3 w-3" />
                {qr.response_time_ms}ms
              </span>

              <span className="inline-flex text-xs px-2 py-1 rounded-full bg-muted text-muted-foreground">
                {formatCost(qr.cost_estimate)}
              </span>

              {qr.ragas_scores && (
                <span className="inline-flex text-xs px-2 py-1 rounded-full bg-blue-500/20 text-blue-400">
                  Faith: {formatScore(qr.ragas_scores.faithfulness)}
                </span>
              )}
            </div>

            {/* HITL banner */}
            {qr.hitl_required && (
              <div className="flex items-center gap-2 text-xs px-3 py-2 rounded bg-yellow-500/10 border border-yellow-500/30 text-yellow-400">
                <AlertTriangle className="h-3 w-3 shrink-0" />
                Pending human review — confidence below threshold
              </div>
            )}

            {/* Sources toggle */}
            {qr.sources.length > 0 && (
              <button
                onClick={() => setShowSources(!showSources)}
                className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors"
              >
                {showSources ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {qr.sources.length} source{qr.sources.length > 1 ? "s" : ""}
              </button>
            )}

            {showSources && <SourcePanel sources={qr.sources} />}
          </div>
        )}
      </div>
    </div>
  );
}

"use client";
import type { Source } from "@/lib/types";
import { ExternalLink } from "lucide-react";

export function SourcePanel({ sources }: { sources: Source[] }) {
  return (
    <div className="space-y-2 mt-1">
      {sources.map((src) => (
        <div
          key={src.chunk_id}
          className="text-xs bg-muted/50 border rounded p-3 space-y-1"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold text-foreground">
              [{src.index}] {src.title || `Chunk ${src.index}`}
            </span>
            <span className="text-muted-foreground shrink-0">
              Score: {(src.score * 100).toFixed(0)}%
            </span>
          </div>
          <p className="text-muted-foreground line-clamp-3">{src.text}</p>
          {src.url && (
            <a
              href={src.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-primary hover:underline"
            >
              <ExternalLink className="h-3 w-3" />
              {src.url}
            </a>
          )}
        </div>
      ))}
    </div>
  );
}

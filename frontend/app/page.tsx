"use client";
import { useState, useEffect } from "react";
import { ChatInterface } from "@/components/chat/ChatInterface";
import { documentsApi } from "@/lib/api";
import type { Document } from "@/lib/types";
import { FileText, CheckSquare, Square } from "lucide-react";
import { formatBytes } from "@/lib/utils";
import { cn } from "@/lib/utils";

export default function HomePage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);

  useEffect(() => {
    documentsApi
      .list()
      .then((docs) => {
        const ready = docs.filter((d) => d.status === "ready");
        setDocuments(ready);
      })
      .catch(() => {});
  }, []);

  const toggleDoc = (id: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  };

  return (
    <div className="flex h-full">
      {/* Sidebar */}
      <aside className="w-64 border-r flex flex-col bg-card shrink-0 hidden lg:flex">
        <div className="p-4 border-b">
          <h2 className="font-semibold text-sm">Knowledge Base</h2>
          <p className="text-xs text-muted-foreground mt-1">
            Select docs to filter queries
          </p>
        </div>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {documents.length === 0 ? (
            <p className="text-xs text-muted-foreground px-2 py-4 text-center">
              No documents yet. Upload some on the Documents page.
            </p>
          ) : (
            documents.map((doc) => (
              <button
                key={doc.id}
                onClick={() => toggleDoc(doc.id)}
                className={cn(
                  "w-full flex items-start gap-2 p-2 rounded text-left text-xs transition-colors",
                  selectedDocIds.includes(doc.id)
                    ? "bg-primary/20 text-primary"
                    : "hover:bg-muted text-muted-foreground"
                )}
              >
                {selectedDocIds.includes(doc.id) ? (
                  <CheckSquare className="h-4 w-4 shrink-0 mt-0.5" />
                ) : (
                  <Square className="h-4 w-4 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0">
                  <p className="font-medium truncate">{doc.filename}</p>
                  <p className="text-muted-foreground">
                    {doc.chunk_count} chunks · {formatBytes(doc.file_size)}
                  </p>
                </div>
              </button>
            ))
          )}
        </div>
        {selectedDocIds.length > 0 && (
          <div className="p-3 border-t">
            <button
              onClick={() => setSelectedDocIds([])}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              Clear selection
            </button>
          </div>
        )}
      </aside>

      {/* Chat */}
      <div className="flex-1 min-w-0">
        <ChatInterface selectedDocIds={selectedDocIds} />
      </div>
    </div>
  );
}

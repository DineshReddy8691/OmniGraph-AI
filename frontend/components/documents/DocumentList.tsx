"use client";
import { useState } from "react";
import type { Document } from "@/lib/types";
import { Trash2, FileText, AlertCircle, Loader2, CheckCircle } from "lucide-react";
import { documentsApi } from "@/lib/api";
import { formatBytes, cn } from "@/lib/utils";

const statusIcon = {
  ready: <CheckCircle className="h-4 w-4 text-green-500" />,
  processing: <Loader2 className="h-4 w-4 animate-spin text-yellow-500" />,
  failed: <AlertCircle className="h-4 w-4 text-destructive" />,
};

export function DocumentList({
  documents,
  onDeleted,
}: {
  documents: Document[];
  onDeleted: () => void;
}) {
  const [deleting, setDeleting] = useState<string | null>(null);

  async function handleDelete(id: string) {
    setDeleting(id);
    try {
      await documentsApi.delete(id);
      onDeleted();
    } catch (e) {
      console.error(e);
    } finally {
      setDeleting(null);
    }
  }

  if (documents.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
        <FileText className="h-12 w-12 mb-3 opacity-40" />
        <p className="text-sm">No documents uploaded yet</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-muted-foreground text-left">
            <th className="pb-3 pr-4 font-medium">Name</th>
            <th className="pb-3 pr-4 font-medium">Type</th>
            <th className="pb-3 pr-4 font-medium">Size</th>
            <th className="pb-3 pr-4 font-medium">Chunks</th>
            <th className="pb-3 pr-4 font-medium">Status</th>
            <th className="pb-3 font-medium">Uploaded</th>
            <th className="pb-3 w-10" />
          </tr>
        </thead>
        <tbody>
          {documents.map((doc) => (
            <tr key={doc.id} className="border-b last:border-0 hover:bg-muted/30">
              <td className="py-3 pr-4">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-muted-foreground shrink-0" />
                  <span className="font-medium truncate max-w-[200px]">{doc.filename}</span>
                </div>
              </td>
              <td className="py-3 pr-4 uppercase text-xs text-muted-foreground">{doc.file_type}</td>
              <td className="py-3 pr-4 text-muted-foreground">{formatBytes(doc.file_size)}</td>
              <td className="py-3 pr-4 text-muted-foreground">{doc.chunk_count}</td>
              <td className="py-3 pr-4">
                <div className="flex items-center gap-1.5">
                  {statusIcon[doc.status] ?? null}
                  <span className="capitalize text-xs">{doc.status}</span>
                </div>
              </td>
              <td className="py-3 pr-4 text-xs text-muted-foreground">
                {new Date(doc.created_at).toLocaleDateString()}
              </td>
              <td className="py-3">
                <button
                  onClick={() => handleDelete(doc.id)}
                  disabled={deleting === doc.id}
                  className="text-muted-foreground hover:text-destructive transition-colors disabled:opacity-40"
                >
                  {deleting === doc.id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Trash2 className="h-4 w-4" />
                  )}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

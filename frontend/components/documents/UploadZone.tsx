"use client";
import { useState, useCallback } from "react";
import { Upload, Loader2, CheckCircle, XCircle } from "lucide-react";
import { documentsApi } from "@/lib/api";
import { formatBytes } from "@/lib/utils";

interface UploadState {
  file: File;
  status: "uploading" | "success" | "error";
  message?: string;
}

export function UploadZone({ onUploaded }: { onUploaded: () => void }) {
  const [dragging, setDragging] = useState(false);
  const [uploads, setUploads] = useState<UploadState[]>([]);

  const handleFiles = useCallback(
    async (files: FileList) => {
      const accepted = Array.from(files).filter((f) => {
        const ext = f.name.split(".").pop()?.toLowerCase();
        return ext === "pdf" || ext === "md" || ext === "markdown";
      });

      if (accepted.length === 0) return;

      const newUploads: UploadState[] = accepted.map((f) => ({
        file: f,
        status: "uploading",
      }));
      setUploads((prev) => [...prev, ...newUploads]);

      for (const file of accepted) {
        try {
          await documentsApi.upload(file);
          setUploads((prev) =>
            prev.map((u) =>
              u.file === file ? { ...u, status: "success" } : u
            )
          );
          onUploaded();
        } catch (err: unknown) {
          setUploads((prev) =>
            prev.map((u) =>
              u.file === file
                ? {
                    ...u,
                    status: "error",
                    message: err instanceof Error ? err.message : "Upload failed",
                  }
                : u
            )
          );
        }
      }
    },
    [onUploaded]
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      if (e.dataTransfer.files) handleFiles(e.dataTransfer.files);
    },
    [handleFiles]
  );

  return (
    <div className="space-y-4">
      <label
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`
          flex flex-col items-center justify-center border-2 border-dashed rounded-xl p-10 cursor-pointer transition-colors
          ${dragging ? "border-primary bg-primary/10" : "border-border hover:border-primary/50"}
        `}
      >
        <Upload className="h-10 w-10 text-muted-foreground mb-3" />
        <p className="text-sm font-medium">Drop PDFs or Markdown files here</p>
        <p className="text-xs text-muted-foreground mt-1">or click to browse</p>
        <input
          type="file"
          accept=".pdf,.md,.markdown"
          multiple
          className="hidden"
          onChange={(e) => e.target.files && handleFiles(e.target.files)}
        />
      </label>

      {uploads.length > 0 && (
        <div className="space-y-2">
          {uploads.map((u, i) => (
            <div
              key={i}
              className="flex items-center gap-3 bg-muted/50 rounded-lg px-4 py-3 text-sm"
            >
              {u.status === "uploading" && (
                <Loader2 className="h-4 w-4 animate-spin text-primary shrink-0" />
              )}
              {u.status === "success" && (
                <CheckCircle className="h-4 w-4 text-green-500 shrink-0" />
              )}
              {u.status === "error" && (
                <XCircle className="h-4 w-4 text-destructive shrink-0" />
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{u.file.name}</p>
                <p className="text-xs text-muted-foreground">
                  {formatBytes(u.file.size)} ·{" "}
                  {u.status === "uploading"
                    ? "Processing..."
                    : u.status === "success"
                    ? "Ready"
                    : u.message}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

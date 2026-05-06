"use client";
import { useState, useEffect, useCallback } from "react";
import { DocumentList } from "@/components/documents/DocumentList";
import { UploadZone } from "@/components/documents/UploadZone";
import { documentsApi } from "@/lib/api";
import type { Document } from "@/lib/types";
import { RefreshCw } from "lucide-react";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const docs = await documentsApi.list();
      setDocuments(docs);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Refresh every 5s if any doc is processing
  useEffect(() => {
    const hasProcessing = documents.some((d) => d.status === "processing");
    if (!hasProcessing) return;
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [documents, load]);

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Documents</h1>
          <p className="text-muted-foreground text-sm mt-1">
            Upload PDFs and Markdown files to your knowledge base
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

      <UploadZone onUploaded={load} />

      <div>
        <h2 className="text-lg font-semibold mb-4">
          Uploaded Documents ({documents.length})
        </h2>
        <DocumentList documents={documents} onDeleted={load} />
      </div>
    </div>
  );
}

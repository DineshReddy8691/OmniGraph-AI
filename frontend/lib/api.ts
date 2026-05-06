import type { Document, QueryResponse, CostRecord, AnalyticsSummary, ReviewItem } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const error = await res.text();
    throw new Error(`API error ${res.status}: ${error}`);
  }
  return res.json() as Promise<T>;
}

// Documents
export const documentsApi = {
  list: () => request<Document[]>("/api/documents"),
  delete: (id: string) =>
    request<void>(`/api/documents/${id}`, { method: "DELETE" }),
  upload: async (file: File): Promise<{ document_id: string; status: string }> => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_URL}/api/documents/upload`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`Upload failed ${res.status}: ${err}`);
    }
    return res.json();
  },
};

// Query
export const queryApi = {
  ask: (query: string, documentIds?: string[]) =>
    request<QueryResponse>("/api/query", {
      method: "POST",
      body: JSON.stringify({ query, document_ids: documentIds }),
    }),
  streamUrl: (query: string, documentIds?: string[]) => {
    const params = new URLSearchParams({ query });
    if (documentIds?.length) params.set("document_ids", documentIds.join(","));
    return `${API_URL}/api/query/stream?${params}`;
  },
};

// Analytics
export const analyticsApi = {
  costs: (days = 30) => request<{ records: CostRecord[]; total_cost: number; total_queries: number }>(`/api/analytics/costs?days=${days}`),
  ragas: (days = 7) => request<{ avg_scores: Record<string, number> }>(`/api/analytics/ragas?days=${days}`),
  summary: () => request<AnalyticsSummary>("/api/analytics/summary"),
};

// HITL Review
export const reviewApi = {
  pending: () => request<ReviewItem[]>("/api/review/pending"),
  approve: (queryLogId: string, notes?: string) =>
    request(`/api/review/${queryLogId}/approve`, {
      method: "POST",
      body: JSON.stringify({ reviewer_notes: notes }),
    }),
  correct: (queryLogId: string, correctedAnswer: string, notes?: string) =>
    request(`/api/review/${queryLogId}/correct`, {
      method: "POST",
      body: JSON.stringify({ corrected_answer: correctedAnswer, reviewer_notes: notes }),
    }),
};

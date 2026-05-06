export interface Document {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  chunk_count: number;
  status: "processing" | "ready" | "failed";
  created_at: string;
}

export interface Source {
  index: number;
  chunk_id: string;
  document_id: string;
  text: string;
  score: number;
  url?: string;
  title?: string;
}

export interface QueryResponse {
  query_id: string;
  answer: string;
  citations: string[];
  sources: Source[];
  cost_estimate: number;
  tokens_used: number;
  verification_status: boolean;
  verification_reason: string;
  hitl_required: boolean;
  response_time_ms: number;
  ragas_scores?: {
    faithfulness: number;
    answer_relevancy: number;
    context_precision: number;
  };
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
  queryResponse?: QueryResponse;
}

export interface CostRecord {
  date: string;
  predicted_cost: number;
  actual_cost: number;
  query_count: number;
  tokens_used: number;
}

export interface AnalyticsSummary {
  total_cost_30d: number;
  total_queries_30d: number;
  avg_ragas_7d: {
    faithfulness: number;
    answer_relevancy: number;
    context_precision: number;
  };
}

export interface ReviewItem {
  query_log_id: string;
  review_id: string | null;
  query: string;
  original_answer: string;
  sources: Source[];
  citations: string[];
  cost_estimate: number;
  verification_passed: boolean;
  created_at: string;
  status: "pending" | "approved" | "corrected";
}

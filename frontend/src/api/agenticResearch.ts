import { apiRequest } from "./client";

export interface ResearchAgentFinding {
  agent: string;
  status: string;
  stance: string;
  finding: string;
  evidence: Record<string, unknown>;
  evidence_source_ids?: string[];
}
export interface AgenticResearchBriefing {
  symbol: string;
  company_name: string;
  as_of: string;
  overall_view: string;
  signal_alignment: string;
  narrative_thesis: string;
  key_risks: string;
  limitations: string[];
  agents: ResearchAgentFinding[];
  sources: { manifest_version?: number; retrieved_at?: string; items?: Array<{source_id: string; source_type: string; provider: string; availability: string; freshness: string; retrieved_at: string; observed_at?: string | null}>; news: Array<{source_id: string; title: string; provider?: string; observed_at?: string | null; retrieved_at?: string; freshness?: string; url?: string | null}>; [key: string]: unknown };
  earnings?: { next_report_date: string | null; availability: string; provider: string };
  disclaimer: string;
}
export const agenticResearchApi = {
  research: (symbol: string) => apiRequest<AgenticResearchBriefing>(`/hidden-gems/research/${encodeURIComponent(symbol)}`),
};

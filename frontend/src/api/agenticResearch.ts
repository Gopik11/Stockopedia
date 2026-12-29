import { apiRequest } from "./client";

export interface ResearchAgentFinding {
  agent: string;
  status: string;
  stance: string;
  finding: string;
  evidence: Record<string, unknown>;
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
  sources: { news: Array<{title: string; publisher?: string; published_at?: string; url?: string | null}>; [key: string]: unknown };
  earnings?: { next_report_date: string | null; availability: string; provider: string };
  disclaimer: string;
}
export const agenticResearchApi = {
  research: (symbol: string) => apiRequest<AgenticResearchBriefing>(`/hidden-gems/research/${encodeURIComponent(symbol)}`),
};

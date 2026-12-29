import { useState } from "react";
import { agenticResearchApi, type AgenticResearchBriefing } from "../api/agenticResearch";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";

const LABELS: Record<string, string> = {
  technical: "Technical analyst",
  fundamental: "Fundamental analyst",
  news_sentiment: "News & sentiment analyst",
  macro_regime: "Macro & regime analyst",
  risk: "Risk analyst",
};

export function AgenticResearchPage() {
  const [symbol, setSymbol] = useState("");
  const [brief, setBrief] = useState<AgenticResearchBriefing | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  async function run() {
    const ticker = symbol.trim().toUpperCase();
    if (!ticker) return;
    setLoading(true); setError(""); setBrief(null);
    try { setBrief(await agenticResearchApi.research(ticker)); }
    catch (e) { setError(e instanceof Error ? e.message : "Research could not be completed."); }
    finally { setLoading(false); }
  }
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Agentic Research & Discovery</h1>
        <p className="mt-1 text-sm text-slate-500">Five specialist analysts examine the available evidence and present their findings separately.</p>
      </header>
      <Card>
        <div className="flex flex-wrap gap-3">
          <label className="sr-only" htmlFor="research-symbol">Stock symbol</label>
          <input id="research-symbol" value={symbol} onChange={e=>setSymbol(e.target.value)} onKeyDown={e=>{if(e.key==="Enter") void run();}} placeholder="Enter ticker, e.g. AAPL" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"/>
          <button type="button" disabled={loading || !symbol.trim()} onClick={()=>void run()} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">{loading ? "Researching…" : "Run deep research"}</button>
        </div>
        <p className="mt-2 text-xs text-slate-500">On-demand provider data. Results disclose missing sources; peer comparison and earnings-call transcript coverage are not yet included.</p>
      </Card>
      {error && <ErrorBanner message={error}/>}
      {brief && <>
        <Card title={`${brief.company_name} (${brief.symbol}) — Research synthesis`}>
          <p className="text-sm font-medium text-slate-900">{brief.narrative_thesis}</p>
          <p className="mt-3 text-sm text-slate-600">Overall view: <strong>{brief.overall_view.replaceAll("_"," ")}</strong> · Evidence alignment: {brief.signal_alignment}</p>
          <p className="mt-2 text-sm text-slate-600">Key risks: {brief.key_risks}</p>
          {brief.limitations.length>0 && <p className="mt-2 text-xs text-amber-700">Data limitations: {brief.limitations.join("; ")}</p>}
          <p className="mt-3 text-xs text-slate-400">As of {new Date(brief.as_of).toLocaleString()}</p>
        </Card>
        <section className="grid gap-4 md:grid-cols-2">
          {brief.agents.map(agent=><Card key={agent.agent} title={LABELS[agent.agent] ?? agent.agent}>
            <div className="mb-2 flex items-center gap-2 text-xs text-slate-500"><span>{agent.status}</span><span>·</span><span>{agent.stance}</span></div>
            <p className="text-sm text-slate-700">{agent.finding}</p>
            <details className="mt-3"><summary className="cursor-pointer text-xs font-medium text-brand-700">Evidence details</summary><pre className="mt-2 overflow-auto whitespace-pre-wrap text-xs text-slate-500">{JSON.stringify(agent.evidence,null,2)}</pre></details>
          </Card>)}
        </section>
        <Card title="Source links">
          {brief.sources.news.length ? <ul className="list-disc space-y-2 pl-5 text-sm">{brief.sources.news.map((item,i)=><li key={item.url+i}><a className="text-brand-700 hover:underline" href={item.url} target="_blank" rel="noreferrer">{item.title}</a><span className="ml-2 text-xs text-slate-400">{item.publisher ?? ""} {item.published_at ?? ""}</span></li>)}</ul> : <p className="text-sm text-slate-500">No linked news headlines returned by the provider.</p>}
        </Card>
        <p className="text-xs text-slate-500">{brief.disclaimer}</p>
      </>}
    </div>
  );
}

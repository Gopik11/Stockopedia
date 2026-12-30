import { useState } from "react";
import { agenticResearchApi, type AgenticResearchBriefing } from "../api/agenticResearch";
import { portfolioApi } from "../api/portfolio";
import { listWatchlist, listWatchlists, type WatchlistMeta } from "../api/watchlist";
import type { Position } from "../api/types";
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
  const [sourceLoading, setSourceLoading] = useState(false);
  const [watchlists, setWatchlists] = useState<WatchlistMeta[]>([]);
  const [watchlistId, setWatchlistId] = useState("");
  const [savedSymbols, setSavedSymbols] = useState<string[]>([]);
  const [sourceLabel, setSourceLabel] = useState("");

  async function run() {
    const ticker = symbol.trim().toUpperCase();
    if (!ticker) return;
    setLoading(true); setError(""); setBrief(null);
    try { setBrief(await agenticResearchApi.research(ticker)); }
    catch (e) { setError(e instanceof Error ? e.message : "Research could not be completed."); }
    finally { setLoading(false); }
  }

  async function loadHoldings() {
    setSourceLoading(true); setError("");
    try {
      const positions: Position[] = await portfolioApi.listPositions();
      const symbols = Array.from(new Set(positions.map(p => p.instrument.symbol).filter(Boolean)));
      setSavedSymbols(symbols); setSourceLabel("Your holdings");
      if (symbols.length) setSymbol(symbols[0]);
      else setError("No holdings were found in your accessible portfolio accounts.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load holdings.");
    } finally { setSourceLoading(false); }
  }

  async function loadWatchlistItems(id: string) {
    if (!id) return;
    setSourceLoading(true); setError("");
    try {
      const items = await listWatchlist(id);
      const symbols = Array.from(new Set(items.map(item => item.symbol).filter(Boolean)));
      setSavedSymbols(symbols); setSourceLabel("Selected watchlist");
      if (symbols.length) setSymbol(symbols[0]);
      else setError("This watchlist has no symbols yet.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load watchlist.");
    } finally { setSourceLoading(false); }
  }

  async function prepareWatchlists() {
    setSourceLoading(true); setError("");
    try {
      const data = await listWatchlists();
      setWatchlists(data);
      const id = data[0]?.id ?? "";
      setWatchlistId(id);
      if (id) await loadWatchlistItems(id);
      else setError("No watchlists are available.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load watchlists.");
      setSourceLoading(false);
    }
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
          <input id="research-symbol" value={symbol} onChange={e=>setSymbol(e.target.value)} onKeyDown={e=>{if(e.key==="Enter") void run();}} placeholder="Enter ticker, e.g. AAPL or NSE:RELIANCE" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"/>
          <button type="button" disabled={loading || !symbol.trim()} onClick={()=>void run()} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">{loading ? "Researching…" : "Run deep research"}</button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button type="button" disabled={sourceLoading} onClick={()=>void loadHoldings()} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 disabled:opacity-50">Load my holdings</button>
          <button type="button" disabled={sourceLoading} onClick={()=>void prepareWatchlists()} className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 disabled:opacity-50">Load my watchlists</button>
          {watchlists.length>0 && <select aria-label="Watchlist" value={watchlistId} onChange={e=>{setWatchlistId(e.target.value); void loadWatchlistItems(e.target.value);}} className="rounded-lg border border-slate-300 px-3 py-2 text-xs">
            {watchlists.map(list=><option key={list.id} value={list.id}>{list.name}</option>)}
          </select>}
          {savedSymbols.length>0 && <select aria-label="Saved stock symbol" value={savedSymbols.includes(symbol)?symbol:savedSymbols[0]} onChange={e=>setSymbol(e.target.value)} className="max-w-full rounded-lg border border-slate-300 px-3 py-2 text-xs">
            {savedSymbols.map(item=><option key={item} value={item}>{item}</option>)}
          </select>}
          {sourceLoading && <span className="text-xs text-slate-500">Loading saved stocks…</span>}
          {sourceLabel && <span className="text-xs text-slate-500">Source: {sourceLabel}</span>}
        </div>
        <p className="mt-2 text-xs text-slate-500">On-demand provider data. Holdings and watchlists are loaded through your authenticated workspace; peer comparison and earnings-call transcript coverage are not yet included; the next earnings calendar date is shown when available.</p>
      </Card>
      {error && <ErrorBanner message={error}/>}
      {brief && <>
        <Card title={`${brief.company_name} (${brief.symbol}) — Research synthesis`}>
          <p className="text-sm font-medium text-slate-900">{brief.narrative_thesis}</p>
          <p className="mt-3 text-sm text-slate-600">Overall view: <strong>{brief.overall_view.replace(/_/g," ")}</strong> · Evidence alignment: {brief.signal_alignment}</p>
          <p className="mt-2 text-sm text-slate-600">Key risks: {brief.key_risks}</p>
          <p className="mt-2 text-sm text-slate-600">Next reported earnings date: <strong>{brief.earnings?.next_report_date ? new Date(`${brief.earnings.next_report_date}T00:00:00`).toLocaleDateString() : "Not available from provider"}</strong></p>
          {brief.limitations.length>0 && <p className="mt-2 text-xs text-amber-700">Data limitations: {brief.limitations.join("; ")}</p>}
          <p className="mt-3 text-xs text-slate-400">Briefing generated {new Date(brief.as_of).toLocaleString()}</p>
        </Card>
        <section className="grid gap-4 md:grid-cols-2">
          {brief.agents.map(agent=><Card key={agent.agent} title={LABELS[agent.agent] ?? agent.agent}>
            <div className="mb-2 flex items-center gap-2 text-xs text-slate-500"><span>{agent.status}</span><span>·</span><span>{agent.stance}</span></div>
            <p className="text-sm text-slate-700">{agent.finding}</p>
            {agent.evidence_source_ids && agent.evidence_source_ids.length>0 && <p className="mt-2 text-xs text-slate-500">Evidence sources: {agent.evidence_source_ids.join(", ")}</p>}
            <details className="mt-3"><summary className="cursor-pointer text-xs font-medium text-brand-700">Evidence details</summary><pre className="mt-2 overflow-auto whitespace-pre-wrap text-xs text-slate-500">{JSON.stringify(agent.evidence,null,2)}</pre></details>
          </Card>)}
        </section>
        <Card title="Evidence sources & freshness">
          <p className="mb-3 text-xs text-slate-500">Retrieved {brief.sources.retrieved_at ? new Date(brief.sources.retrieved_at).toLocaleString() : "time unavailable"}. Unknown timestamps are not treated as fresh.</p>
          {brief.sources.items?.map(item=><div key={item.source_id} className="border-b border-slate-100 py-2 text-sm last:border-0"><div className="font-medium text-slate-800">{item.source_type.replace(/_/g," ")}</div><div className="text-xs text-slate-500">{item.provider} · {item.availability} · freshness: {item.freshness}</div></div>)}
          {brief.sources.news.length ? <ul className="mt-2 list-disc space-y-2 pl-5 text-sm">{brief.sources.news.map((item,i)=><li key={item.source_id ?? (item.url ?? item.title)+i}>{item.url ? <a className="text-brand-700 hover:underline" href={item.url} target="_blank" rel="noreferrer">{item.title}</a> : <span>{item.title}</span>}<span className="ml-2 text-xs text-slate-400">{item.provider ?? ""} · {item.observed_at ?? "publication time unknown"} · {item.freshness ?? "unknown"}</span></li>)}</ul> : <p className="mt-2 text-sm text-slate-500">No linked news headlines returned by the provider.</p>}
        </Card>
        <p className="text-xs text-slate-500">{brief.disclaimer}</p>
      </>}
    </div>
  );
}

import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Spinner } from "../components/ui/Spinner";
import { useAskQuestion, useModuleGuides } from "../hooks/useOnboarding";
import type { ModuleGuide } from "../api/types";

function ModuleGuideCard({ module }: { module: ModuleGuide }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-lg border border-slate-200">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex w-full items-center justify-between px-4 py-3 text-left"
      >
        <span className="text-sm font-semibold text-slate-900">{module.title}</span>
        <span className="text-slate-400">{expanded ? "−" : "+"}</span>
      </button>
      {expanded && (
        <div className="space-y-3 border-t border-slate-100 px-4 py-3 text-sm text-slate-700">
          <p>
            <span className="font-semibold text-slate-900">What it does: </span>
            {module.what_it_does}
          </p>
          <p>
            <span className="font-semibold text-slate-900">Why it matters: </span>
            {module.why_it_matters}
          </p>
          <p>
            <span className="font-semibold text-slate-900">How to interpret it: </span>
            {module.how_to_interpret}
          </p>
          <p>
            <span className="font-semibold text-slate-900">What high/low values imply: </span>
            {module.high_low_implications}
          </p>
          <p className="text-slate-500">
            <span className="font-semibold">Limitations: </span>
            {module.limitations}
          </p>
        </div>
      )}
    </div>
  );
}

interface QaTurn {
  question: string;
  answer: string;
  disclaimer: string;
}

export function GuidancePage() {
  const { modules, loading: guidesLoading, error: guidesError } = useModuleGuides();
  const { loading: askLoading, error: askError, ask } = useAskQuestion();
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<QaTurn[]>([]);

  async function handleAsk() {
    const trimmed = question.trim();
    if (!trimmed) return;
    const result = await ask(trimmed);
    setHistory((prev) => [...prev, { question: result.question, answer: result.answer, disclaimer: result.disclaimer }]);
    setQuestion("");
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Onboarding &amp; Guidance</h1>
      <p className="text-sm text-slate-500">
        Plain-English explanations of how StockNova's analytics work, how to read them, and what they can and
        can't do. This assistant never tells you to buy, sell, or hold anything — it only explains what's on
        screen.
      </p>

      <Card title="How Each Module Works">
        {guidesLoading && <Spinner />}
        {guidesError && <ErrorBanner message={guidesError.message} />}
        <div className="space-y-2">
          {modules.map((module) => (
            <ModuleGuideCard key={module.key} module={module} />
          ))}
        </div>
      </Card>

      <Card title="Ask a Question">
        <p className="mb-3 text-sm text-slate-500">
          Ask about anything on this page — how to read a chart, what a signal means, or why a preference
          isn't a hard filter. Answers are grounded in StockNova's real, documented behavior.
        </p>

        {history.length > 0 && (
          <div className="mb-4 space-y-4">
            {history.map((turn, i) => (
              <div key={i} className="rounded-lg border border-slate-200 p-3">
                <p className="text-sm font-semibold text-slate-900">Q: {turn.question}</p>
                <p className="mt-1 whitespace-pre-line text-sm text-slate-700">{turn.answer}</p>
                <p className="mt-2 text-xs italic text-slate-400">{turn.disclaimer}</p>
              </div>
            ))}
          </div>
        )}

        <div className="flex gap-2">
          <input
            type="text"
            className="w-full rounded-lg border border-slate-300 p-2 text-sm"
            placeholder="e.g. What does a risk-off regime mean?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleAsk();
            }}
          />
          <Button onClick={handleAsk} disabled={askLoading || !question.trim()}>
            {askLoading ? "Asking…" : "Ask"}
          </Button>
        </div>
        {askError && <ErrorBanner message={askError.message} />}
      </Card>
    </div>
  );
}

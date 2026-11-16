import { Link } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { useMarket } from "../market/MarketProvider";

const FEATURES = [
  {
    title: "Holdings",
    description: "Real positions, real cost basis, real P&L — computed from your own trades, not a demo.",
  },
  {
    title: "Performance & Risk",
    description: "Benchmark comparison, drawdown, and concentration tracked against your actual portfolio history.",
  },
  {
    title: "Alerts & Health",
    description: "Real email alerts for concentration, drawdown, and correlation spikes — evaluated on demand or daily.",
  },
  {
    title: "Optimization",
    description: "Mean-variance, risk-parity, and factor-aware allocation run against your real holdings' price history.",
  },
  {
    title: "Weekly Report",
    description: "A generated PDF summary of your book's week — regime, drift, and top contributors.",
  },
  {
    title: "Broker Sync",
    description: "Connect a broker and keep positions and trades synced automatically.",
  },
];

export function LandingPage() {
  const { brand_name: brand } = useMarket();
  return (
    <div>
      <section className="mx-auto max-w-6xl px-6 py-20 text-center">
        <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
          Portfolio intelligence for your real holdings
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-slate-600">
          Track performance, risk, and allocation from your actual trades — not a demo dataset. Built for individual
          investors first, with a Firm plan for teams who share a book.
        </p>
        <div className="mt-8 flex items-center justify-center gap-4">
          <Link to="/register">
            <Button className="px-6 py-3 text-base">Start free Mini trial</Button>
          </Link>
          <Link to="/pricing">
            <Button variant="secondary" className="px-6 py-3 text-base">
              See pricing
            </Button>
          </Link>
        </div>
        <p className="mt-4 text-xs text-slate-400">
          No credit card required. {brand} explains your numbers — it never tells you to buy, sell, or hold.
        </p>
      </section>

      <section className="border-t border-slate-100 bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-6">
          <h2 className="text-center text-2xl font-semibold text-slate-900">What you get from day one</h2>
          <div className="mt-10 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => (
              <div key={feature.title} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-brand-700">{feature.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-16">
        <div className="grid grid-cols-1 gap-8 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 p-8">
            <h3 className="text-lg font-semibold text-slate-900">Individual investors</h3>
            <p className="mt-2 text-sm text-slate-600">
              Register with just an email — no company name required. You get your own personal workspace on a free
              14-day Mini trial, immediately.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 p-8">
            <h3 className="text-lg font-semibold text-slate-900">Firms & teams</h3>
            <p className="mt-2 text-sm text-slate-600">
              A shared workspace where members see the same books, with roles, audit logs, and every module Mini
              has. Enterprise workspaces are set up by our team — reach out and we'll get you started.
            </p>
          </div>
        </div>
      </section>

      <section className="border-t border-slate-100 bg-brand-50 py-16 text-center">
        <h2 className="text-2xl font-semibold text-slate-900">Ready to see your own numbers?</h2>
        <div className="mt-6">
          <Link to="/register">
            <Button className="px-6 py-3 text-base">Start free Mini trial</Button>
          </Link>
        </div>
      </section>
    </div>
  );
}

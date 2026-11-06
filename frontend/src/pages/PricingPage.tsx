import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { billingApi, type PublicPlan } from "../api/billing";
import { ApiError } from "../api/client";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Spinner } from "../components/ui/Spinner";
import { formatMoney } from "../market/format";
import { useMarket } from "../market/MarketProvider";

const FEATURE_LABELS: Record<string, string> = {
  labs: "Lab modules (Analytics, ML signals, predictive suite, and more)",
  roles: "Member roles (owner/admin/pm/viewer)",
  audit: "Audit log",
  multi_book_rollup: "Multi-book rollup across the workspace",
  ai_notes: "AI-written notes and summaries",
  weekly_pdf: "Weekly PDF report",
  broker_import: "Broker sync",
  sso: "Single sign-on",
};

// India's Lab has no research pages (ML signals, stock picks) until a SEBI path exists.
const INDIA_LABS_LABEL = "Lab modules (Analytics, scenario and predictive risk suite, and more)";

function formatPrice(cents: number, currency: string, interval: string): string {
  if (cents === 0) return "Custom";
  return `${formatMoney(cents / 100, { currency, minimumFractionDigits: 0, maximumFractionDigits: 2 })} / ${interval}`;
}

export function PricingPage() {
  const market = useMarket();
  const india = market.code === "IN";
  const [plans, setPlans] = useState<PublicPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    billingApi
      .listPublicPlans()
      .then(setPlans)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load plans"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-5xl px-6 py-16">
      <div className="text-center">
        <h1 className="text-3xl font-bold text-slate-900">Simple, honest pricing</h1>
        <p className="mt-3 text-slate-600">Start free on Mini. Upgrade when your workspace needs more.</p>
      </div>

      {loading && (
        <div className="mt-10 flex justify-center">
          <Spinner />
        </div>
      )}
      {error && (
        <div className="mt-10">
          <ErrorBanner message={error} />
        </div>
      )}

      {!loading && !error && (
        <div className="mt-12 space-y-8">
          {india ? (
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center">
              <p className="text-sm font-semibold text-slate-900">Every workspace includes capital gains tracking</p>
              <p className="mt-1 text-sm text-slate-600">
                FIFO cost-basis lots on NSE and BSE holdings, STCG/LTCG classification by financial year, and a CSV
                export for your CA — the same on Mini and Enterprise. Not tax software, not investment advice.
              </p>
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center">
              <p className="text-sm font-semibold text-slate-900">Every workspace includes real US tax tooling</p>
              <p className="mt-1 text-sm text-slate-600">
                FIFO cost-basis lots, wash-sale candidate detection, a 1099-style CSV export, and support for
                taxable + IRA accounts in one workspace — the same on Mini and Enterprise. Not tax software, not
                investment advice.
              </p>
            </div>
          )}
          <div className="grid grid-cols-1 gap-8 sm:grid-cols-2">
          {plans.map((plan) => {
            const isEnterprise = plan.code === "enterprise";
            return (
              <div
                key={plan.code}
                className={`rounded-2xl border p-8 shadow-sm ${
                  isEnterprise ? "border-brand-300 bg-brand-50" : "border-slate-200 bg-white"
                }`}
              >
                <h2 className="text-xl font-semibold text-slate-900">{plan.name}</h2>
                <p className="mt-2 text-3xl font-bold text-slate-900">{formatPrice(plan.price_cents, plan.currency, plan.interval)}</p>
                {plan.trial_days > 0 && (
                  <p className="mt-1 text-sm text-slate-500">{plan.trial_days}-day free trial</p>
                )}
                {plan.seat_limit && <p className="mt-1 text-sm text-slate-500">Up to {plan.seat_limit} seats</p>}

                <ul className="mt-6 space-y-2 text-sm text-slate-700">
                  {Object.entries(plan.features)
                    // A feature this deployment's market has off (e.g. broker sync on India) isn't on offer.
                    .filter(([key, enabled]) => enabled && market.features[key] !== false)
                    .map(([key]) => (
                      <li key={key} className="flex gap-2">
                        <span className="text-brand-600">✓</span>
                        <span>{(india && key === "labs" ? INDIA_LABS_LABEL : FEATURE_LABELS[key]) ?? key}</span>
                      </li>
                    ))}
                </ul>

                <div className="mt-8">
                  {isEnterprise ? (
                    <a href="mailto:sales@stocknova.example">
                      <Button variant="secondary" className="w-full">
                        Contact us
                      </Button>
                    </a>
                  ) : (
                    <Link to="/register">
                      <Button className="w-full">Start free trial</Button>
                    </Link>
                  )}
                </div>
                {isEnterprise && (
                  <p className="mt-3 text-center text-xs text-slate-500">
                    Enterprise workspaces are set up by our team — not available through self-serve registration.
                  </p>
                )}
              </div>
            );
          })}
          </div>
        </div>
      )}
    </div>
  );
}

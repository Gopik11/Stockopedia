import { NavLink } from "react-router-dom";

const links = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/guide", label: "Onboarding & Guidance" },
  { to: "/holdings", label: "Holdings" },
  { to: "/analytics", label: "Analytics" },
  { to: "/scenarios", label: "Scenario Simulator" },
  { to: "/ai", label: "AI Console" },
  { to: "/factors", label: "Factor Model" },
  { to: "/attribution", label: "Attribution" },
  { to: "/optimize", label: "Optimization" },
  { to: "/alerts", label: "Alerts & Health" },
  { to: "/daily-briefing", label: "AI Daily Briefing" },
  { to: "/live-market", label: "Live Market" },
  { to: "/broker-sync", label: "Broker Sync" },
  { to: "/risk-monitor", label: "Live Risk Monitor" },
  { to: "/ai-live-monitor", label: "AI Live Monitor" },
  { to: "/predict/volatility", label: "Volatility Forecast" },
  { to: "/predict/regime", label: "Regime Detection" },
  { to: "/predict/factors", label: "Factor Forecast" },
  { to: "/predict/stress", label: "Correlation & Stress" },
  { to: "/predict/signals", label: "ML Signals" },
  { to: "/predict/portfolio-risk", label: "Predictive Portfolio Risk" },
  { to: "/predict/insights", label: "AI Predictive Insights" },
  { to: "/daily-intelligence", label: "Daily Intelligence" },
  { to: "/signal-intelligence", label: "Signal Intelligence" },
  { to: "/weekly-report", label: "Weekly Report" },
  { to: "/portfolio-optimization", label: "Portfolio Optimization" },
  { to: "/data-validation", label: "Data Validation" },
  { to: "/model-portfolio", label: "Model Portfolio Builder" },
  { to: "/benchmark", label: "Benchmark Comparison" },
];

export function Sidebar() {
  return (
    <aside className="w-60 shrink-0 border-r border-slate-200 bg-white">
      <div className="px-5 py-6">
        <span className="text-lg font-bold text-brand-700">StockNova</span>
      </div>
      <nav className="flex flex-col gap-1 px-3">
        {links.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            className={({ isActive }) =>
              `rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
              }`
            }
          >
            {link.label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}

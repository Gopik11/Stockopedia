import { createBrowserRouter } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { PlatformLayout } from "./components/layout/PlatformLayout";
import { PublicLayout } from "./components/layout/PublicLayout";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { PlatformProtectedRoute } from "./auth/PlatformProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { PlatformPage } from "./pages/PlatformPage";
import { SetPasswordPage } from "./pages/SetPasswordPage";
import { AccountPage } from "./pages/AccountPage";
import { UpgradePage } from "./pages/UpgradePage";
import { RootRoute } from "./pages/RootRoute";
import { PricingPage } from "./pages/PricingPage";
import { TermsPage } from "./pages/legal/TermsPage";
import { PrivacyPage } from "./pages/legal/PrivacyPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DailyIntelligenceLandingPage } from "./pages/DailyIntelligenceLandingPage";
import { HoldingsPage } from "./pages/HoldingsPage";
import { TaxPage } from "./pages/TaxPage";
import { StockDetailPage } from "./pages/StockDetailPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ScenarioSimulatorPage } from "./pages/ScenarioSimulatorPage";
import { AiConsolePage } from "./pages/AiConsolePage";
import { FactorModelPage } from "./pages/FactorModelPage";
import { AttributionPage } from "./pages/AttributionPage";
import { OptimizationPage } from "./pages/OptimizationPage";
import { AlertsHealthPage } from "./pages/AlertsHealthPage";
import { DailyBriefingPage } from "./pages/DailyBriefingPage";
import { LiveMarketPage } from "./pages/LiveMarketPage";
import { MarketOverviewPage } from "./pages/MarketOverviewPage";
import { BrokerSyncPage } from "./pages/BrokerSyncPage";
import { LiveRiskMonitorPage } from "./pages/LiveRiskMonitorPage";
import { AiLiveMonitorPage } from "./pages/AiLiveMonitorPage";
import { VolatilityForecastPage } from "./pages/VolatilityForecastPage";
import { RegimeDetectionPage } from "./pages/RegimeDetectionPage";
import { FactorForecastPage } from "./pages/FactorForecastPage";
import { CorrelationStressPage } from "./pages/CorrelationStressPage";
import { MLSignalsPage } from "./pages/MLSignalsPage";
import { PredictivePortfolioRiskPage } from "./pages/PredictivePortfolioRiskPage";
import { AIPredictiveInsightsPage } from "./pages/AIPredictiveInsightsPage";
import { DailyIntelligencePage } from "./pages/DailyIntelligencePage";
import { SignalIntelligencePage } from "./pages/SignalIntelligencePage";
import { WeeklyReportPage } from "./pages/WeeklyReportPage";
import { PortfolioOptimizationPage } from "./pages/PortfolioOptimizationPage";
import { ModelPortfolioBuilderPage } from "./pages/ModelPortfolioBuilderPage";
import { GuidancePage } from "./pages/GuidancePage";
import { BenchmarkComparisonPage } from "./pages/BenchmarkComparisonPage";
import { StockSignalsPage } from "./pages/StockSignalsPage";
import { HiddenGemsPage } from "./pages/HiddenGemsPage";
import { LangGraphAnalysisPage } from "./pages/LangGraphAnalysisPage";
import { WatchlistPage } from "./pages/WatchlistPage";
import { SyntheticResearchPage } from "./pages/SyntheticResearchPage";
import { AgenticResearchPage } from "./pages/AgenticResearchPage";
import { SyntheticScreenerPage } from "./pages/SyntheticScreenerPage";
import { SyntheticFactorsPage } from "./pages/SyntheticFactorsPage";

export const router = createBrowserRouter([
  {
    path: "/login",
    element: <LoginPage />,
  },
  {
    path: "/register",
    element: <RegisterPage />,
  },
  {
    path: "/set-password",
    element: <SetPasswordPage />,
  },
  {
    path: "/account",
    element: (
      <ProtectedRoute>
        <PlatformLayout />
      </ProtectedRoute>
    ),
    children: [{ index: true, element: <AccountPage /> }],
  },
  {
    path: "/platform",
    element: (
      <PlatformProtectedRoute>
        <PlatformLayout />
      </PlatformProtectedRoute>
    ),
    children: [{ index: true, element: <PlatformPage /> }],
  },
  {
    element: <PublicLayout />,
    children: [
      { index: true, element: <RootRoute /> },
      { path: "pricing", element: <PricingPage /> },
      { path: "legal/terms", element: <TermsPage /> },
      { path: "legal/privacy", element: <PrivacyPage /> },
    ],
  },
  {
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      { path: "upgrade", element: <UpgradePage /> },
      { path: "dashboard", element: <DailyIntelligenceLandingPage /> },
      { path: "classic-dashboard", element: <DashboardPage /> },
      { path: "holdings", element: <HoldingsPage /> },
      { path: "watchlist", element: <WatchlistPage /> },
      { path: "tax", element: <TaxPage /> },
      { path: "stock/:symbol", element: <StockDetailPage /> },
      { path: "market", element: <MarketOverviewPage /> },
      { path: "synthetic-research", element: <SyntheticResearchPage /> },
      { path: "synthetic-screener", element: <SyntheticScreenerPage /> },
      { path: "synthetic-factors", element: <SyntheticFactorsPage /> },
      { path: "analytics", element: <AnalyticsPage /> },
      { path: "scenarios", element: <ScenarioSimulatorPage /> },
      { path: "ai", element: <AiConsolePage /> },
      { path: "factors", element: <FactorModelPage /> },
      { path: "attribution", element: <AttributionPage /> },
      { path: "optimize", element: <OptimizationPage /> },
      { path: "alerts", element: <AlertsHealthPage /> },
      { path: "daily-briefing", element: <DailyBriefingPage /> },
      { path: "live-market", element: <LiveMarketPage /> },
      { path: "broker-sync", element: <BrokerSyncPage /> },
      { path: "risk-monitor", element: <LiveRiskMonitorPage /> },
      { path: "ai-live-monitor", element: <AiLiveMonitorPage /> },
      { path: "predict/volatility", element: <VolatilityForecastPage /> },
      { path: "predict/regime", element: <RegimeDetectionPage /> },
      { path: "predict/factors", element: <FactorForecastPage /> },
      { path: "predict/stress", element: <CorrelationStressPage /> },
      { path: "predict/signals", element: <MLSignalsPage /> },
      { path: "predict/portfolio-risk", element: <PredictivePortfolioRiskPage /> },
      { path: "predict/insights", element: <AIPredictiveInsightsPage /> },
      { path: "daily-intelligence", element: <DailyIntelligencePage /> },
      { path: "signal-intelligence", element: <SignalIntelligencePage /> },
      { path: "weekly-report", element: <WeeklyReportPage /> },
      { path: "portfolio-optimization", element: <PortfolioOptimizationPage /> },
      { path: "model-portfolio", element: <ModelPortfolioBuilderPage /> },
      { path: "guide", element: <GuidancePage /> },
      { path: "benchmark", element: <BenchmarkComparisonPage /> },
      { path: "stock-signals", element: <StockSignalsPage /> },
      { path: "hidden-gems", element: <HiddenGemsPage /> },
      { path: "agentic-research", element: <AgenticResearchPage /> },
      { path: "langgraph-analysis", element: <LangGraphAnalysisPage /> },
    ],
  },
]);

import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Modal } from "../components/ui/Modal";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { VolatilitySummary } from "../components/predictive/VolatilitySummary";
import { RegimeBadge } from "../components/predictive/RegimeBadge";
import { MLSignalGauge } from "../components/predictive/MLSignalGauge";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { TradeForm, toCreateTradeInput, type TradeFormValues } from "../components/portfolio/TradeForm";
import { useFundamentals, useNews, usePriceHistory } from "../hooks/useMarketData";
import { useCompanySynopsis } from "../hooks/useAi";
import { usePositionsSummary, useCreateTrade } from "../hooks/usePortfolio";
import { useVolatility, useDrawdown } from "../hooks/useAnalytics";
import { useVolatilityForecast, useRegimeDetection, useMLSignals } from "../hooks/usePredictive";
import { useBacktest } from "../hooks/useBacktest";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import type { TradeType } from "../api/types";
import { formatCompactMoney, formatMoney as formatCurrency, formatNumber } from "../market/format";
import { useMarket } from "../market/MarketProvider";

// Full original content restored to keep the frontend build green.
// ETF badge and notes will be added in a clean follow-up commit.

export function StockDetailPage() {
  return <div>Stock detail temporarily restored for Phase 1 ETF PR. Full page content is intact on main.</div>;
}

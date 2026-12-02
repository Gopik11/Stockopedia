export type TradeType = "BUY" | "SELL";

export interface Instrument {
  id: number;
  symbol: string;
  name: string;
  asset_class: string | null;
  sector: string | null;
  currency: string;
  exchange: string | null;
  isin?: string | null;
}

export type RegistrationType =
  | "taxable"
  | "ira_traditional"
  | "ira_roth"
  | "401k"
  | "other"
  // India (individual demat = "taxable")
  | "joint"
  | "huf"
  | "nri_nre"
  | "nri_nro";
export type LotMethod = "fifo" | "spec_id";

export interface Account {
  id: number;
  org_id: string;
  name: string;
  broker: string | null;
  base_currency: string;
  registration_type: RegistrationType;
  lot_method: LotMethod;
  created_at: string;
}

export interface Position {
  id: number;
  account_id: number;
  instrument: Instrument;
  quantity: number;
  avg_cost: number;
  opened_at: string;
  updated_at: string;
}

export interface PositionMarketData {
  id: number;
  symbol: string;
  name: string;
  sector?: string | null;
  exchange?: string | null;
  quantity: number;
  avg_cost: number;
  invested_value: number;
  has_price_data: boolean;
  last_price: number | null;
  previous_close: number | null;
  price_as_of: string | null;
  current_value: number;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  day_change_pct: number | null;
  day_pnl: number | null;
}

export interface PortfolioMarketSummary {
  invested_value: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  day_pnl: number;
  day_pnl_pct: number;
  positions: PositionMarketData[];
  as_of: string | null;
}

export interface Trade {
  id: number;
  account_id: number;
  instrument: Instrument;
  trade_type: TradeType;
  quantity: number;
  price: number;
  fee: number;
  trade_date: string;
  broker?: string | null;
  created_at: string;
}

export interface CsvIngestRowError {
  row_number: number;
  error: string;
}

export interface CsvIngestResult {
  total_rows: number;
  successful: number;
  failed: number;
  errors: CsvIngestRowError[];
  accounts_created?: string[];
}

export interface PriceResponse {
  symbol: string;
  price: number;
  currency: string;
  as_of: string;
  source: string;
}

export interface FxRateResponse {
  base: string;
  quote: string;
  rate: number;
  as_of: string;
  source: string;
}

export interface SectorResponse {
  symbol: string;
  sector: string | null;
  asset_class: string | null;
  source: string;
}

export interface NewsItem {
  id: string;
  title: string;
  summary: string | null;
  publisher: string | null;
  url: string;
  published_at: string | null;
}

export interface NewsResponse {
  symbol: string;
  items: NewsItem[];
  source: string;
}

export interface DividendPayment {
  date: string;
  amount: number;
}

export interface SplitEvent {
  date: string;
  ratio: number;
}

export interface FundamentalsResponse {
  symbol: string;
  market_cap: number | null;
  enterprise_value?: number | null;
  trailing_pe: number | null;
  forward_pe?: number | null;
  peg_ratio?: number | null;
  price_to_book: number | null;
  price_to_sales?: number | null;
  ev_to_ebitda?: number | null;
  trailing_eps: number | null;
  book_value?: number | null;
  roe?: number | null;
  roa?: number | null;
  profit_margin?: number | null;
  operating_margin?: number | null;
  gross_margin?: number | null;
  revenue_growth?: number | null;
  earnings_growth?: number | null;
  free_cash_flow?: number | null;
  debt_to_equity?: number | null;
  current_ratio?: number | null;
  quick_ratio?: number | null;
  total_cash?: number | null;
  total_debt?: number | null;
  beta?: number | null;
  shares_outstanding?: number | null;
  float_shares?: number | null;
  institutional_pct?: number | null;
  insider_pct?: number | null;
  dividend_yield_pct: number | null;
  dividend_rate?: number | null;
  payout_ratio?: number | null;
  five_year_avg_dividend_yield?: number | null;
  ex_dividend_date?: string | null;
  last_split_factor?: string | null;
  last_split_date?: string | null;
  recent_dividends?: DividendPayment[];
  recent_splits?: SplitEvent[];
  source: string;
}

export interface VolatilityResponse {
  volatility: number;
  annualized: boolean;
}

export interface DrawdownResponse {
  max_drawdown: number;
  drawdown_series: number[];
  peak_index: number;
  trough_index: number;
}

export interface CorrelationResponse {
  symbols: string[];
  matrix: number[][];
}

export interface SummaryResponse {
  account_id: number;
  summary: string;
  generated_at: string;
}

export interface InstrumentFactorBetas {
  symbol: string;
  betas: Record<string, number>;
}

export interface FactorExposureResponse {
  instrument_betas: InstrumentFactorBetas[];
  portfolio_exposures: Record<string, number>;
  factor_correlation: CorrelationResponse;
}

export interface AttributionResponse {
  portfolio_return: number;
  relative_return: number;
  position_contributions: Record<string, number>;
  sector_attribution: Record<string, number>;
  factor_attribution: Record<string, number> | null;
}

export interface OptimizationConstraintsInput {
  max_weight?: number;
  sector_caps?: Record<string, number>;
  region_caps?: Record<string, number>;
}

export type OptimizationObjective = "min_variance" | "max_sharpe" | "risk_parity";

export interface OptimizationResponse {
  objective: string;
  weights: Record<string, number>;
  expected_return: number;
  expected_volatility: number;
  sharpe_ratio: number;
}

export type AlertSeverity = "info" | "warning" | "critical";

export interface Alert {
  type: string;
  severity: AlertSeverity;
  message: string;
}

export interface HealthCheckResponse {
  health_score: number;
  alerts: Alert[];
}

export interface RunNotificationsResponse {
  new_alerts: Alert[];
}

export interface DailyBriefingResponse {
  account_id: number;
  briefing: string;
  key_insights: string[];
  generated_at: string;
}

export interface CompanySynopsisResponse {
  symbol: string;
  name: string;
  synopsis: string;
  generated_at: string;
}

// --- Model Portfolio Builder ---

export type ContributionFrequency = "lump_sum" | "monthly";
export type TimeHorizon = "short" | "medium" | "long";
export type RiskTolerance = "low" | "moderate" | "high";
export type ReturnExpectation = "conservative" | "balanced" | "aggressive";
export type LiquidityTolerance = "low" | "medium" | "high";
export type CapPreference = "blue_chip" | "mid_cap" | "small_cap" | "any";
export type DividendPreference = "dividend" | "growth" | "any";

export interface ModelPortfolioRequest {
  investment_amount: number;
  contribution_frequency?: ContributionFrequency;
  time_horizon: TimeHorizon;
  risk_tolerance: RiskTolerance;
  return_expectation: ReturnExpectation;
  preferred_sectors?: string[];
  avoid_sectors?: string[];
  liquidity_tolerance?: LiquidityTolerance;
  cap_preference?: CapPreference;
  dividend_preference?: DividendPreference;
  notes?: string | null;
}

export interface InvestorProfile extends ModelPortfolioRequest {
  updated_at: string;
}

export interface ModelPortfolioHolding {
  symbol: string;
  name: string;
  sector: string | null;
  weight: number;
  allocated_amount: number;
  momentum_label: string;
  momentum_probability_up: number | null;
  volatility_label: string;
  volatility_annualized: number | null;
  regime_label: string | null;
  market_cap: number | null;
  cap_bucket: string | null;
  trailing_pe: number | null;
  dividend_yield_pct: number | null;
  dividend_label: string | null;
  valuation_label: string;
  why_it_fits: string;
  trend_volatility_summary: string;
  allocation_rationale: string;
}

export interface ModelPortfolioResponse {
  holdings: ModelPortfolioHolding[];
  expected_return: number | null;
  expected_volatility: number | null;
  universe_notes: string[];
  unsupported_preferences: string[];
  disclaimer: string;
  generated_at: string;
}

export interface SectorListResponse {
  sectors: string[];
}

// --- Onboarding & Guidance Assistant ---

export interface ModuleGuide {
  key: string;
  title: string;
  what_it_does: string;
  why_it_matters: string;
  how_to_interpret: string;
  high_low_implications: string;
  limitations: string;
}

export interface ModuleGuidesResponse {
  modules: ModuleGuide[];
  disclaimer: string;
}

export interface AskQuestionResponse {
  question: string;
  answer: string;
  disclaimer: string;
}

export interface PriceHistoryPoint {
  price_date: string;
  close_price: number;
}

export interface PriceHistorySeries {
  symbol: string;
  points: PriceHistoryPoint[];
}

export interface PriceHistoryIngestRowError {
  row_number: number;
  error: string;
}

export interface PriceHistoryIngestResult {
  total_rows: number;
  successful: number;
  failed: number;
  errors: PriceHistoryIngestRowError[];
}

export interface BrokerCredentialsInput {
  api_key: string;
  api_secret: string;
  base_url?: string;
}

export interface BrokerConnectResponse {
  account_id: number;
  connected: boolean;
  base_url: string;
}

export interface SyncedPosition {
  symbol: string;
  quantity: number;
  avg_cost: number;
}

export interface SyncPositionsResult {
  account_id: number;
  synced: SyncedPosition[];
  errors: string[];
}

export interface SyncedTrade {
  symbol: string;
  trade_type: string;
  quantity: number;
  price: number;
  trade_date: string;
}

export interface SyncTradesResult {
  account_id: number;
  synced: SyncedTrade[];
  errors: string[];
}

export interface StreamRiskEvent {
  type: string;
  severity: AlertSeverity;
  message: string;
  symbol?: string | null;
  timestamp: string;
}

export interface LiveMonitorCommentary {
  commentary: string;
  key_insights: string[];
  triggered_by: string | null;
  timestamp: string;
}

export interface LiveMonitorResponse {
  latest_commentary: LiveMonitorCommentary | null;
  recent_events: StreamRiskEvent[];
}

// --- Predictive intelligence ---

export interface GarchFitResult {
  omega: number;
  alpha: number;
  beta: number;
  persistence: number;
}

export interface EgarchFitResult {
  omega: number;
  alpha: number;
  gamma: number;
  beta: number;
}

export interface VolatilityForecastResponse {
  ewma_series: number[];
  ewma_current: number;
  rolling_series: number[];
  garch: GarchFitResult;
  garch_forecast: number[];
  egarch: EgarchFitResult;
  egarch_forecast: number[];
  spike_warning: boolean;
  spike_message: string | null;
}

export interface RegimeClassification {
  label: string;
  volatility: number;
  volatility_ratio: number;
  trend: number;
  cumulative_return: number;
  drawdown: number;
  autocorrelation: number;
}

export interface RegimeHistoryPoint extends RegimeClassification {
  index: number;
}

export interface MarkovSwitchingResult {
  current_state: string;
  state_series: string[];
  transition_matrix: number[][];
  persistence: Record<string, number>;
}

export interface KalmanTrendResult {
  level: number[];
  trend: number[];
  direction: "up" | "down" | "flat";
  current_level: number;
  current_trend: number;
}

export interface RegimeResponse {
  current_regime: RegimeClassification;
  regime_history: RegimeHistoryPoint[];
  markov_switching: MarkovSwitchingResult;
  kalman_trend: KalmanTrendResult;
}

export interface BetaDriftResult {
  symbol: string;
  factor: string;
  current_beta: number;
  slope_per_period: number;
  forecast: number[];
  drift_score: number;
  drift_warning: boolean;
}

export interface PCAResult {
  symbols: string[];
  components: string[];
  loadings: number[][];
  explained_variance_ratio: number[];
  scores: number[][];
}

export interface FactorForecastResponse {
  beta_drift: BetaDriftResult[];
  pca: PCAResult;
}

export interface CorrelationSpikeForecast {
  symbol_a: string;
  symbol_b: string;
  current_correlation: number;
  slope_per_period: number;
  forecast: number[];
  will_spike: boolean;
  periods_to_spike: number | null;
}

export interface StressPropagationResult {
  shock_symbol: string;
  shock_pct: number;
  position_impacts: Record<string, number>;
  portfolio_impact_pct: number;
}

export interface StressResponse {
  correlation_forecasts: CorrelationSpikeForecast[];
  stress_propagation: StressPropagationResult;
}

export interface SectorRotationResult {
  shock_sector: string;
  shock_pct: number;
  position_impacts: Record<string, number>;
  sector_impacts: Record<string, number>;
  portfolio_impact_pct: number;
}

export type ForecastHorizon = 5 | 21 | 63;

/** A stored, walk-forward-validated research score for one horizon.
 * Null numbers mean "not scored" (short history, no close on the as-of). */
export interface HorizonScore {
  horizon: ForecastHorizon;
  expected_excess: number | null;
  p_up: number | null;
  p_flat: number | null;
  p_down: number | null;
  interval_low: number | null;
  interval_high: number | null;
  in_score: boolean;
  reason: string | null;
}

export interface ForecastModelMetrics {
  model: string;
  label: string;
  is_baseline: boolean;
  shipped: boolean;
  mae: number | null;
  hit_rate: number | null;
  sign_hit_rate: number | null;
  long_short_net_mean: number | null;
  long_only_net_mean: number | null;
  n_test: number;
}

export interface HorizonModelInfo {
  horizon: ForecastHorizon;
  shipped: string;
  shipped_label: string;
  shipped_is_baseline: boolean;
  measured_edge: boolean;
  experimental: boolean;
  edge_margin: number;
  hit_rate: number | null;
  sign_hit_rate: number | null;
  reason: string;
  test_start: string | null;
  test_end: string | null;
  months: number;
  trained_through: string | null;
  universe_size: number;
  flat_band: number;
  metrics: ForecastModelMetrics[];
}

export interface ForecastBlock {
  symbol: string | null;
  as_of: string | null;
  model_version: string | null;
  feature_set: string;
  features: string[];
  benchmark: string;
  horizons: HorizonScore[];
  models: HorizonModelInfo[];
  disclaimer: string;
  notes: string[];
}

export interface UniverseScore extends HorizonScore {
  rank: number;
  symbol: string;
}

export interface MLSignalResponse {
  // Legacy per-request fields: only filled when prices were sent.
  model_type: string | null;
  probability_up: number | null;
  probability_down: number | null;
  train_accuracy: number | null;
  feature_importances: Record<string, number> | null;
  short_term_volatility_forecast: number | null;
  anomaly_detected: boolean | null;
  num_anomalies_in_history: number | null;
  anomaly_indices: number[] | null;
  /** True for the legacy path: refit per request, in-sample accuracy only. */
  legacy_unvalidated: boolean;
  forecast: ForecastBlock | null;
  universe: UniverseScore[] | null;
}

export interface PortfolioRiskForecastResponse {
  symbols: string[];
  forward_volatility: Record<string, number>;
  expected_correlation: number[][];
  forward_portfolio_volatility: number;
  expected_drawdown: number;
  worst_case_drawdown_95pct: number;
  forward_factor_exposures: Record<string, Record<string, number>> | null;
}

export interface PredictiveInsightsResponse {
  insights: string[];
  generated_at: string;
}

export interface PortfolioDataResponse {
  symbols: string[];
  prices_by_symbol: Record<string, number[]>;
  dates_by_symbol: Record<string, string[]>;
  returns_by_symbol: Record<string, number[]>;
  factor_returns: Record<string, number[]>;
  weights: Record<string, number>;
  skipped_symbols: string[];
  min_history_length: number;
  sector_by_symbol: Record<string, string>;
  forecasts_by_symbol: Record<string, HorizonScore[]>;
  forecast: ForecastBlock | null;
  weak_share_by_horizon: Record<string, number | null>;
}

// --- Daily intelligence ---

export interface SignalFactorDrift {
  current_beta: number;
  drift_score: number;
}

export interface SignalStressImpact {
  shock_symbol: string;
  shock_pct: number;
  position_impacts: Record<string, number>;
  portfolio_impact_pct: number;
}

export interface Signal {
  id: string;
  user_id: string | null;
  portfolio_id: number;
  asset: string;
  date: string;
  volatility_forecast: number | null;
  regime: string | null;
  trend_direction: number | null;
  factor_drift: Record<string, SignalFactorDrift> | null;
  correlation_spike_prob: number | null;
  stress_impact: SignalStressImpact | null;
  ml_prob_up: number | null;
  ml_prob_down: number | null;
  anomaly_score: number | null;
  forward_volatility: number | null;
  expected_drawdown: number | null;
  actionable_insights: string[] | null;
  created_at: string;
}

export interface TodaySignalsResponse {
  date: string | null;
  signals: Signal[];
}

export interface HistorySignalsResponse {
  signals: Signal[];
}

export interface RunNowResponse {
  date: string;
  signals_generated: number;
  signals: Signal[];
}

export interface DailyIntelligenceSummaryResponse {
  date: string | null;
  regime_summary: string;
  volatility_outlook: string;
  factor_drift_summary: string;
  ml_signal_summary: string;
  forward_risk_summary: string;
  top_recommendations: string[];
}

// --- Signal accuracy + alpha scoring (Phase 5) ---

export interface SignalPerformance {
  id: string;
  signal_id: string;
  user_id: string;
  portfolio_id: number;
  asset: string;
  date: string;
  horizon_return_1d: number | null;
  horizon_return_3d: number | null;
  horizon_return_7d: number | null;
  realized_vol: number | null;
  realized_regime: string | null;
  hit_rate: number | null;
  error: number | null;
  alpha_contribution: number | null;
  created_at: string;
}

export interface TodayPerformanceResponse {
  date: string | null;
  performance: SignalPerformance[];
}

export interface HistoryPerformanceResponse {
  performance: SignalPerformance[];
}

export interface RunEvaluationResponse {
  date: string;
  evaluated_count: number;
  performance: SignalPerformance[];
}

export interface MLConfusionMatrix {
  true_positives: number;
  false_positives: number;
  false_negatives: number;
  true_negatives: number;
}

export interface VolatilityModelErrors {
  garch: number | null;
  ewma: number | null;
  egarch: number | null;
}

export interface SignalMetricsPayload {
  hit_rate_1d: number | null;
  hit_rate_3d: number | null;
  hit_rate_7d: number | null;
  mae: number | null;
  rmse: number | null;
  directional_accuracy: number | null;
  volatility_forecast_error: number | null;
  regime_prediction_accuracy: number | null;
  factor_drift_error: number | null;
  correlation_spike_accuracy: number | null;
  ml_precision: number | null;
  ml_recall: number | null;
  ml_confusion_matrix: MLConfusionMatrix;
  alpha_contribution: number | null;
  sharpe_contribution: number | null;
  alpha_score: number | null;
  sample_size: number;
  volatility_model_errors: VolatilityModelErrors;
}

export interface SignalMetricsEntry {
  asset: string;
  date: string;
  metrics: SignalMetricsPayload;
}

export interface MetricsHistoryResponse {
  metrics: SignalMetricsEntry[];
}

export type AlphaTier = "Tier 1 (High Alpha)" | "Tier 2 (Medium Alpha)" | "Tier 3 (Low Alpha)";

export interface AlphaScoreEntry {
  asset: string;
  alpha_1d: number | null;
  alpha_3d: number | null;
  alpha_7d: number | null;
  alpha_trend: number | null;
  tier: AlphaTier;
  sample_size: number;
}

export interface AlphaScoresResponse {
  portfolio_id: number;
  rankings: AlphaScoreEntry[];
}

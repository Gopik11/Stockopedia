/**
 * Lightweight ETF detection for Phase 1.
 * Uses a curated list of common US/India ETFs plus simple pattern matching.
 * Prices, charts, and analysis continue to use the existing stock pipeline.
 */

const KNOWN_ETFS = new Set([
  // US broad market & factor
  "SPY", "IVV", "VOO", "QQQ", "IWM", "DIA", "VTI", "ITOT", "SCHB",
  "VUG", "VTV", "SCHG", "SCHV", "IWF", "IWD", "MTUM", "QUAL", "VLUE",
  // US sector
  "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC",
  // US bond / other
  "AGG", "BND", "TLT", "IEF", "SHY", "LQD", "HYG", "GLD", "SLV", "VNQ",
  // India
  "NIFTYBEES", "BANKBEES", "JUNIORBEES", "GOLDBEES", "LIQUIDBEES",
  "SETFNIF50", "SETFNIFBK", "ICICINIFTY", "HDFCNIFTY",
]);

/** Returns true if the symbol is likely an ETF. */
export function isEtf(symbol: string | null | undefined): boolean {
  if (!symbol) return false;
  const s = symbol.trim().toUpperCase();
  if (KNOWN_ETFS.has(s)) return true;
  // Common patterns
  if (s.endsWith("BEES") || s.endsWith("ETF") || s.includes("NIFTY")) return true;
  return false;
}

/** Human-readable label for the asset type. */
export function assetTypeLabel(symbol: string | null | undefined): "ETF" | "Stock" {
  return isEtf(symbol) ? "ETF" : "Stock";
}

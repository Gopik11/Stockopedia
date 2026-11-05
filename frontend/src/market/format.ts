import { US_MARKET, type MarketProfile } from "./types";

/* Formatting for the deployment's market. Plain functions (not a hook) so
 * module-level helpers can use them; MarketProvider sets the active market
 * once at startup, before anything renders. */

let activeMarket: MarketProfile = US_MARKET;

export function setActiveMarket(market: MarketProfile): void {
  activeMarket = market;
}

export function getActiveMarket(): MarketProfile {
  return activeMarket;
}

/** A plain number in the market's locale (en-US: 1,234,567.89; en-IN: 12,34,567.89). */
export function formatNumber(value: number, options?: Intl.NumberFormatOptions): string {
  return new Intl.NumberFormat(activeMarket.locale, options).format(value);
}

/** An amount in the market's currency ($1,234.50 / ₹1,234.50). */
export function formatMoney(value: number, options?: Intl.NumberFormatOptions & { currency?: string }): string {
  const { currency, ...rest } = options ?? {};
  return new Intl.NumberFormat(activeMarket.locale, {
    style: "currency",
    currency: currency ?? activeMarket.currency,
    ...rest,
  }).format(value);
}

/** Large amounts, the way each market reads them: $1.23B on US;
 * ₹12.35 L / ₹1.20 Cr (lakh = 1e5, crore = 1e7) on India. */
export function formatCompactMoney(value: number): string {
  if (activeMarket.currency === "INR") {
    const abs = Math.abs(value);
    const sign = value < 0 ? "-" : "";
    const amount = (n: number) => new Intl.NumberFormat(activeMarket.locale, { maximumFractionDigits: 2 }).format(n);
    if (abs >= 1e7) return `${sign}₹${amount(abs / 1e7)} Cr`;
    if (abs >= 1e5) return `${sign}₹${amount(abs / 1e5)} L`;
    return formatMoney(value, { maximumFractionDigits: 2 });
  }
  // minimumFractionDigits: 0 explicitly: older ICU (Node 20, some browsers)
  // otherwise pads currency to 2 decimals ("$45.60M" instead of "$45.6M").
  return formatMoney(value, { notation: "compact", minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

/** A timestamp in the market's locale, in the viewer's own time zone. */
export function formatDateTime(value: string | number | Date): string {
  return new Date(value).toLocaleString(activeMarket.locale);
}

/** The tax/financial year a date falls in: "2026" (calendar year) or
 * "FY 2026-27" (India, April to March). */
export function fiscalYearLabel(value: Date = new Date()): string {
  const start = activeMarket.fiscal_year_start_month;
  if (start === 1) return String(value.getFullYear());
  const startYear = value.getMonth() + 1 >= start ? value.getFullYear() : value.getFullYear() - 1;
  return `FY ${startYear}-${String((startYear + 1) % 100).padStart(2, "0")}`;
}

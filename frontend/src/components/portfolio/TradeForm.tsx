import { useState, type FormEvent } from "react";
import type { CreateTradeInput } from "../../api/portfolio";
import type { TradeType } from "../../api/types";
import { Button } from "../ui/Button";
import { getActiveMarket } from "../../market/format";
import { SymbolSearchInput } from "./SymbolSearchInput";

export interface TradeFormValues {
  accountId: number;
  symbol: string;
  tradeType: TradeType;
  quantity: number;
  price: number;
  fee: number;
  tradeDate: string;
  exchange?: string;
  companyName?: string;
  sector?: string;
  broker?: string;
  isin?: string;
}

/** The API request for a submitted form; blank optional details are left out. */
export function toCreateTradeInput(values: TradeFormValues): CreateTradeInput {
  const optional = (value?: string) => (value && value.trim() ? value.trim() : undefined);
  const isin = optional(values.isin)?.toUpperCase();
  return {
    account_id: values.accountId,
    symbol: values.symbol,
    trade_type: values.tradeType,
    quantity: values.quantity,
    price: values.price,
    fee: values.fee,
    trade_date: values.tradeDate,
    exchange: optional(values.exchange),
    company_name: optional(values.companyName),
    sector: optional(values.sector),
    broker: optional(values.broker),
    isin: isin && isin.length === 12 ? isin : undefined,
  };
}

const INPUT = "rounded-lg border border-slate-300 px-3 py-2 text-sm";

interface TradeFormProps {
  accountId: number;
  onSubmit: (values: TradeFormValues) => Promise<unknown>;
  initialSymbol?: string;
  initialTradeType?: TradeType;
}

export function TradeForm({ accountId, onSubmit, initialSymbol = "", initialTradeType = "BUY" }: TradeFormProps) {
  const [symbol, setSymbol] = useState(initialSymbol);
  const [tradeType, setTradeType] = useState<TradeType>(initialTradeType);
  const [quantity, setQuantity] = useState("");
  const [price, setPrice] = useState("");
  const [fee, setFee] = useState("0");
  const [tradeDate, setTradeDate] = useState(() => new Date().toISOString().slice(0, 16));
  const india = getActiveMarket().code === "IN";
  const [exchange, setExchange] = useState("NSE");
  const [showDetails, setShowDetails] = useState(false);
  const [companyName, setCompanyName] = useState("");
  const [sector, setSector] = useState("");
  const [broker, setBroker] = useState("");
  const [isin, setIsin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        accountId,
        symbol,
        tradeType,
        quantity: Number(quantity),
        price: Number(price),
        fee: Number(fee),
        tradeDate: new Date(tradeDate).toISOString(),
        exchange: india ? exchange : undefined,
        companyName,
        sector,
        broker,
        isin,
      });
      setSymbol("");
      setQuantity("");
      setPrice("");
      setFee("0");
      setCompanyName("");
      setSector("");
      setIsin("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record trade");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      <SymbolSearchInput
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        value={symbol}
        required
        onChange={(sym, hint) => {
          setSymbol(sym);
          if (hint?.name) setCompanyName(hint.name);
          if (hint?.sector) setSector(hint.sector ?? "");
          if (hint?.isin) setIsin(hint.isin ?? "");
          if (hint?.exchange && india) setExchange(hint.exchange);
        }}
      />
      {india && (
        <select
          className={INPUT}
          aria-label="Exchange"
          value={exchange}
          onChange={(e) => setExchange(e.target.value)}
          title="Used when the symbol has no NSE:/BSE: prefix"
        >
          <option value="NSE">NSE</option>
          <option value="BSE">BSE</option>
        </select>
      )}
      <select
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        value={tradeType}
        onChange={(e) => setTradeType(e.target.value as TradeType)}
      >
        <option value="BUY">BUY</option>
        <option value="SELL">SELL</option>
      </select>
      <input
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        type="number"
        step="any"
        placeholder="Quantity"
        value={quantity}
        onChange={(e) => setQuantity(e.target.value)}
        required
      />
      <input
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        type="number"
        step="any"
        placeholder="Price"
        value={price}
        onChange={(e) => setPrice(e.target.value)}
        required
      />
      <input
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        type="number"
        step="any"
        placeholder="Fee"
        value={fee}
        onChange={(e) => setFee(e.target.value)}
      />
      <input
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        type="datetime-local"
        value={tradeDate}
        onChange={(e) => setTradeDate(e.target.value)}
      />
      <button
        type="button"
        className="col-span-full justify-self-start text-sm font-medium text-brand-600 hover:text-brand-700"
        onClick={() => setShowDetails((open) => !open)}
      >
        {showDetails ? "− Hide details" : "+ Company, sector, broker, ISIN (optional)"}
      </button>
      {showDetails && (
        <>
          <input className={INPUT} placeholder="Company name" value={companyName} onChange={(e) => setCompanyName(e.target.value)} />
          <input className={INPUT} placeholder="Sector" value={sector} onChange={(e) => setSector(e.target.value)} />
          <input className={INPUT} placeholder="Broker" value={broker} onChange={(e) => setBroker(e.target.value)} />
          <input
            className={INPUT}
            placeholder="ISIN (12 chars)"
            value={isin}
            maxLength={12}
            onChange={(e) => setIsin(e.target.value.toUpperCase())}
          />
        </>
      )}
      {error && <p className="col-span-full text-sm text-red-600">{error}</p>}
      <div className="col-span-full">
        <Button type="submit" disabled={submitting}>
          {submitting ? "Recording…" : "Record trade"}
        </Button>
      </div>
    </form>
  );
}

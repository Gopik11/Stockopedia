import { useState, type FormEvent } from "react";
import type { TradeType } from "../../api/types";
import { Button } from "../ui/Button";
import { getActiveMarket } from "../../market/format";

export interface TradeFormValues {
  accountId: number;
  symbol: string;
  tradeType: TradeType;
  quantity: number;
  price: number;
  fee: number;
  tradeDate: string;
}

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
      });
      setSymbol("");
      setQuantity("");
      setPrice("");
      setFee("0");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record trade");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      <input
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        placeholder={getActiveMarket().code === "IN" ? "Symbol, e.g. NSE:RELIANCE or BSE:RELIANCE" : "Symbol"}
        value={symbol}
        onChange={(e) => setSymbol(e.target.value.toUpperCase())}
        required
      />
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
      <div className="col-span-full flex items-center gap-3">
        <Button type="submit" disabled={submitting}>
          {submitting ? "Recording…" : "Record Trade"}
        </Button>
        {error && <span className="text-sm text-red-600">{error}</span>}
      </div>
    </form>
  );
}

import { useState, type FormEvent } from "react";
import type { UpdateTradeInput } from "../../api/portfolio";
import type { Trade, TradeType } from "../../api/types";
import { Button } from "../ui/Button";

const INPUT = "rounded-lg border border-slate-300 px-3 py-2 text-sm";

function toLocalInputValue(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 16);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

interface EditTradeFormProps {
  trade: Trade;
  onSubmit: (input: UpdateTradeInput) => Promise<unknown>;
  onCancel: () => void;
}

export function EditTradeForm({ trade, onSubmit, onCancel }: EditTradeFormProps) {
  const [tradeType, setTradeType] = useState<TradeType>(trade.trade_type);
  const [quantity, setQuantity] = useState(String(trade.quantity));
  const [price, setPrice] = useState(String(trade.price));
  const [fee, setFee] = useState(String(trade.fee ?? 0));
  const [tradeDate, setTradeDate] = useState(() => toLocalInputValue(trade.trade_date));
  const [broker, setBroker] = useState(trade.broker ?? "");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const input: UpdateTradeInput = {
        trade_type: tradeType,
        quantity: Number(quantity),
        price: Number(price),
        fee: Number(fee),
        trade_date: new Date(tradeDate).toISOString(),
        broker: broker.trim() ? broker.trim() : null,
      };
      await onSubmit(input);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update trade");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <p className="text-sm text-slate-600">
        Editing <span className="font-semibold text-slate-900">{trade.instrument.symbol}</span>
        {trade.instrument.name !== trade.instrument.symbol ? ` · ${trade.instrument.name}` : ""}. Symbol and
        account cannot be changed — delete and re-record if those are wrong.
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <select className={INPUT} value={tradeType} onChange={(e) => setTradeType(e.target.value as TradeType)}>
          <option value="BUY">BUY</option>
          <option value="SELL">SELL</option>
        </select>
        <input
          className={INPUT}
          type="number"
          step="any"
          placeholder="Quantity"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          required
        />
        <input
          className={INPUT}
          type="number"
          step="any"
          placeholder="Price"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          required
        />
        <input
          className={INPUT}
          type="number"
          step="any"
          placeholder="Fee"
          value={fee}
          onChange={(e) => setFee(e.target.value)}
        />
        <input
          className={INPUT}
          type="datetime-local"
          value={tradeDate}
          onChange={(e) => setTradeDate(e.target.value)}
          required
        />
        <input
          className={INPUT}
          placeholder="Broker"
          value={broker}
          onChange={(e) => setBroker(e.target.value)}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={submitting}>
          {submitting ? "Saving…" : "Save changes"}
        </Button>
        <Button type="button" variant="secondary" onClick={onCancel} disabled={submitting}>
          Cancel
        </Button>
        {error && <span className="text-sm text-red-600">{error}</span>}
      </div>
    </form>
  );
}

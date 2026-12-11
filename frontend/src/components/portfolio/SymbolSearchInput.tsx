import { useEffect, useId, useRef, useState } from "react";
import { portfolioApi, type InstrumentHint } from "../../api/portfolio";
import { getActiveMarket } from "../../market/format";

interface SymbolSearchInputProps {
  value: string;
  onChange: (symbol: string, hint?: InstrumentHint) => void;
  className?: string;
  required?: boolean;
}

export function SymbolSearchInput({ value, onChange, className, required }: SymbolSearchInputProps) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [hits, setHits] = useState<InstrumentHint[]>([]);
  const [busy, setBusy] = useState(false);
  const blurTimer = useRef<number | null>(null);
  const india = getActiveMarket().code === "IN";
  const placeholder = india
    ? "Symbol, e.g. NSE:RELIANCE — type to search"
    : "Symbol — type to search held instruments";

  useEffect(() => {
    const q = value.trim();
    if (q.length < 1) {
      setHits([]);
      return;
    }
    let cancelled = false;
    const t = window.setTimeout(() => {
      setBusy(true);
      portfolioApi
        .searchInstruments(q)
        .then((rows) => {
          if (!cancelled) setHits(rows);
        })
        .catch(() => {
          if (!cancelled) setHits([]);
        })
        .finally(() => {
          if (!cancelled) setBusy(false);
        });
    }, 200);
    return () => {
      cancelled = true;
      window.clearTimeout(t);
    };
  }, [value]);

  function pick(row: InstrumentHint) {
    onChange(row.symbol, row);
    setOpen(false);
  }

  return (
    <div className="relative">
      <input
        className={className}
        placeholder={placeholder}
        value={value}
        required={required}
        autoComplete="off"
        role="combobox"
        aria-label="Symbol"
        aria-expanded={open && hits.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        onChange={(e) => {
          onChange(e.target.value.toUpperCase());
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => {
          blurTimer.current = window.setTimeout(() => setOpen(false), 150);
        }}
      />
      {open && (hits.length > 0 || busy) && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-48 w-full overflow-auto rounded-lg border border-slate-200 bg-white py-1 text-sm shadow-lg"
        >
          {busy && hits.length === 0 && <li className="px-3 py-2 text-slate-400">Searching…</li>}
          {hits.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                role="option"
                className="flex w-full items-start gap-2 px-3 py-2 text-left hover:bg-slate-50"
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => pick(row)}
              >
                <span className="font-medium text-slate-900">{row.symbol}</span>
                <span className="truncate text-slate-500">{row.name}</span>
                {row.exchange && (
                  <span className="ml-auto shrink-0 text-xs text-slate-400">{row.exchange}</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

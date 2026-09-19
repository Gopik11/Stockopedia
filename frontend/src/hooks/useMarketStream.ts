import { useWebSocketChannel } from "./useWebSocketChannel";

interface MarketSnapshotMessage {
  type: "snapshot";
  prices: Record<string, number>;
}

interface PriceTickMessage {
  symbol: string;
  price: number;
  timestamp: string;
  exchange?: string;
  market_open?: boolean;
}

type MarketMessage = MarketSnapshotMessage | PriceTickMessage;

export interface PricePoint {
  price: number;
  timestamp: string;
}

export interface SymbolMeta {
  exchange: string;
  marketOpen: boolean;
  lastUpdated: string;
}

export function useMarketStream() {
  const { messages, connected, error } = useWebSocketChannel<MarketMessage>("/ws/market", 500);

  const prices: Record<string, number> = {};
  const history: Record<string, PricePoint[]> = {};
  const meta: Record<string, SymbolMeta> = {};

  for (const message of messages) {
    if ("type" in message && message.type === "snapshot") {
      Object.assign(prices, message.prices);
    } else if ("symbol" in message) {
      prices[message.symbol] = message.price;
      history[message.symbol] = [
        ...(history[message.symbol] ?? []),
        { price: message.price, timestamp: message.timestamp },
      ];
      if (message.exchange !== undefined && message.market_open !== undefined) {
        meta[message.symbol] = {
          exchange: message.exchange,
          marketOpen: message.market_open,
          lastUpdated: message.timestamp,
        };
      }
    }
  }

  return { prices, history, meta, connected, error };
}

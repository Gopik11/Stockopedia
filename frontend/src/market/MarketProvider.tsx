import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { apiRequest } from "../api/client";
import { setActiveMarket } from "./format";
import { US_MARKET, type MarketProfile } from "./types";

// Default US: components rendered without a provider (tests) behave as the
// US product always has.
const MarketContext = createContext<MarketProfile>(US_MARKET);

/** Loads this deployment's market (GET /market, public) once, before the app
 * renders, so no screen ever flashes the wrong currency or brand. Falls back
 * to the US profile if the request fails. */
export function MarketProvider({ children }: { children: ReactNode }) {
  const [market, setMarket] = useState<MarketProfile | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiRequest<MarketProfile>("/market", { skipAuthRefresh: true })
      .catch(() => US_MARKET)
      .then((profile) => {
        if (cancelled) return;
        setActiveMarket(profile);
        document.title = profile.brand_name;
        setMarket(profile);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (market === null) return null;
  return <MarketContext.Provider value={market}>{children}</MarketContext.Provider>;
}

export function useMarket(): MarketProfile {
  return useContext(MarketContext);
}

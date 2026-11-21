import { useContext } from "react";
import { AuthContext } from "../auth/AuthContext";
import { useMarket } from "../market/MarketProvider";

/** What the LangGraph analysis UI may show for this user on this deployment.
 * - `enabled`: the deployment serves /ai/graphs/* at all (GET /market
 *   capabilities.langgraph; off by default).
 * - `research`: holdings analysis and the hidden-gems scanner read research
 *   data, so they also need the Lab plan and the market's research feature —
 *   the same gates the API enforces.
 * Reads the auth context directly (not useAuth) so a page rendered outside
 * an AuthProvider simply gets "no access" instead of an error. */
export function useLangGraphAccess(): { enabled: boolean; research: boolean } {
  const market = useMarket();
  const entitlements = useContext(AuthContext)?.entitlements;
  const enabled = Boolean(market.capabilities?.langgraph);
  const research = enabled && Boolean(entitlements?.features?.labs) && Boolean(market.features.research);
  return { enabled, research };
}
